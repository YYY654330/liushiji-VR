#include "SoyCupLiquidComponent.h"

#include "Algo/Reverse.h"
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "ProceduralMeshComponent.h"

namespace
{
constexpr int32 WallSides = 32;
constexpr double FullMl = 250.0;
constexpr double Gravity = 980.0;
constexpr int32 SurfaceSides = 64;
constexpr int32 SurfaceRings = 6;
constexpr int32 JetSides = 8;
constexpr int32 JetRings = 9;
constexpr int32 MaxDrops = 26;
}

struct USoyCupLiquidComponent::FCavity
{
    FVector Bottom[WallSides];
    FVector Rim[WallSides];
    FVector WallNormal[WallSides];
    double FloorZ;
    double LipZ;
    double MlPerCubicCm;
    double AperturePerEdge;

    FCavity(FVector2D Floor, FVector2D Lip, double Headspace, const FVector& Scale)
        : FloorZ(Floor.Y * Scale.Z), LipZ(Lip.Y * Scale.Z)
    {
        const double AreaFactor = WallSides * 0.5 * FMath::Sin(2.0 * UE_DOUBLE_PI / WallSides) * Scale.X * Scale.Y;
        const double FullDepth = (Lip.Y - Floor.Y - Headspace) * Scale.Z;
        const double FullRadius = FMath::Lerp(Floor.X, Lip.X, FullDepth / (LipZ - FloorZ));
        const double FullVolume = AreaFactor * FullDepth *
            (FMath::Square(Floor.X) + Floor.X * FullRadius + FMath::Square(FullRadius)) / 3.0;
        MlPerCubicCm = FullMl / FullVolume;
        AperturePerEdge = AreaFactor * FMath::Square(Lip.X) / WallSides;
        for (int32 Index = 0; Index < WallSides; ++Index)
        {
            const double Angle = 2.0 * UE_DOUBLE_PI * Index / WallSides;
            const FVector Radial(Scale.X * FMath::Cos(Angle), Scale.Y * FMath::Sin(Angle), 0);
            Bottom[Index] = Radial * Floor.X + FVector(0, 0, FloorZ);
            Rim[Index] = Radial * Lip.X + FVector(0, 0, LipZ);
        }
        for (int32 Index = 0; Index < WallSides; ++Index)
        {
            const int32 Next = (Index + 1) % WallSides;
            WallNormal[Index] = (Bottom[Next] - Bottom[Index]).Cross(Rim[Index] - Bottom[Index]).GetSafeNormal();
        }
    }
};

namespace
{
template <int32 InlineSize>
void ClipFace(TConstArrayView<FVector> Points, TConstArrayView<double> Heights, double Plane,
    TArray<FVector, TInlineAllocator<InlineSize>>& Result)
{
    Result.Reset();
    for (int32 Index = 0; Index < Points.Num(); ++Index)
    {
        const int32 Next = (Index + 1) % Points.Num();
        const double Distance = Heights[Index] - Plane;
        const double NextDistance = Heights[Next] - Plane;
        if (Distance <= 0.0)
        {
            Result.Add(Points[Index]);
        }
        if ((Distance < 0.0 && NextDistance > 0.0) || (Distance > 0.0 && NextDistance < 0.0))
        {
            Result.Add(FMath::Lerp(Points[Index], Points[Next], Distance / (Distance - NextDistance)));
        }
    }
}
}

struct USoyCupLiquidComponent::FSection
{
    const FCavity& Cavity;
    FVector Normal;
    double BottomHeights[WallSides];
    double RimHeights[WallSides];
    double Lowest = TNumericLimits<double>::Max();
    double Highest = TNumericLimits<double>::Lowest();

    FSection(const FCavity& InCavity, const FVector& InNormal) : Cavity(InCavity), Normal(InNormal)
    {
        for (int32 Index = 0; Index < WallSides; ++Index)
        {
            BottomHeights[Index] = Normal.Dot(Cavity.Bottom[Index]);
            RimHeights[Index] = Normal.Dot(Cavity.Rim[Index]);
            Lowest = FMath::Min3(Lowest, BottomHeights[Index], RimHeights[Index]);
            Highest = FMath::Max3(Highest, BottomHeights[Index], RimHeights[Index]);
        }
    }

    double Volume(double Plane) const
    {
        // Signed tetrahedra from the clipped faces to a point on the liquid plane.
        // The cut face lies on this plane and contributes zero.
        const FVector Origin = Normal * Plane;
        double SixTimesVolume = 0.0;
        TArray<FVector, TInlineAllocator<WallSides + 2>> Polygon;
        const auto Accumulate = [&]()
        {
            for (int32 Index = 1; Index + 1 < Polygon.Num(); ++Index)
            {
                SixTimesVolume += (Polygon[0] - Origin).Dot(
                    (Polygon[Index] - Origin).Cross(Polygon[Index + 1] - Origin));
            }
        };
        for (int32 Index = 0; Index < WallSides; ++Index)
        {
            const int32 Next = (Index + 1) % WallSides;
            const FVector Points[] = {Cavity.Bottom[Index], Cavity.Bottom[Next], Cavity.Rim[Next], Cavity.Rim[Index]};
            const double Heights[] = {BottomHeights[Index], BottomHeights[Next], RimHeights[Next], RimHeights[Index]};
            ClipFace(MakeArrayView(Points), MakeArrayView(Heights), Plane, Polygon);
            Accumulate();
        }
        ClipFace(MakeArrayView(Cavity.Rim), MakeArrayView(RimHeights), Plane, Polygon);
        Accumulate();
        ClipFace(MakeArrayView(Cavity.Bottom), MakeArrayView(BottomHeights), Plane, Polygon);
        Algo::Reverse(Polygon);
        Accumulate();
        return FMath::Max(0.0, SixTimesVolume / 6.0);
    }

    double Solve(double AmountMl) const
    {
        const double TargetVolume = AmountMl / Cavity.MlPerCubicCm;
        double Low = Lowest;
        double High = Highest;
        for (int32 Iteration = 0; Iteration < 16; ++Iteration)
        {
            const double Plane = (Low + High) * 0.5;
            if (Volume(Plane) < TargetVolume)
            {
                Low = Plane;
            }
            else
            {
                High = Plane;
            }
        }
        return (Low + High) * 0.5;
    }

    double SpillRate(double Plane) const
    {
        double Weir = 0.0;
        double Orifice = 0.0;
        for (int32 Index = 0; Index < WallSides; ++Index)
        {
            const int32 Next = (Index + 1) % WallSides;
            const double EdgeLength = (Cavity.Rim[Next] - Cavity.Rim[Index]).Length();
            for (double Alpha : {0.211324865, 0.788675135})
            {
                const double Head = FMath::Max(0.0, Plane - FMath::Lerp(RimHeights[Index], RimHeights[Next], Alpha));
                Weir += Head * FMath::Sqrt(Head) * EdgeLength * 0.5;
            }
            const double MidHeight = (RimHeights[Index] + RimHeights[Next] + Normal.Z * Cavity.LipZ) / 3.0;
            Orifice += FMath::Sqrt(FMath::Max(0.0, Plane - MidHeight)) * Cavity.AperturePerEdge;
        }
        // A downward-facing opening drains across its area. Near horizontal it pours over the rim.
        const double Inversion = FMath::SmoothStep(0.16, 0.92, -Normal.Z);
        return FMath::Lerp(0.43 * Weir, 0.58 * Orifice, Inversion)
            * FMath::Sqrt(2.0 * Gravity) * Cavity.MlPerCubicCm;
    }
};

namespace
{
void AddQuad(TArray<int32>& Triangles, int32 A, int32 B, int32 C, int32 D)
{
    Triangles.Append({A, C, B, A, D, C});
}

struct FVisualMesh
{
    TArray<FVector> Vertices;
    TArray<FVector> Normals;
    TArray<FVector2D> UVs;
    TArray<FLinearColor> Colors;
    TArray<int32> Triangles;

    void Vertex(const FVector& Position, const FVector2D& UV, double Contact = 0.0)
    {
        Vertices.Add(Position);
        UVs.Add(UV);
        Colors.Emplace(Contact, 0, 0, 1);
    }

    void Commit(UProceduralMeshComponent& Mesh, int32 Section)
    {
        const FProcMeshSection* Existing = Mesh.GetProcMeshSection(Section);
        if (Existing && Existing->ProcVertexBuffer.Num() == Vertices.Num())
        {
            Mesh.UpdateMeshSection_LinearColor(Section, Vertices, Normals, UVs, Colors, {}, false);
        }
        else
        {
            Mesh.CreateMeshSection_LinearColor(Section, Vertices, Triangles, Normals, UVs, Colors, {}, false);
        }
        Mesh.SetMeshSectionVisible(Section, true);
    }

    void CalculateNormals(const FVector& DefaultNormal)
    {
        Normals.SetNumZeroed(Vertices.Num());
        for (int32 Index = 0; Index < Triangles.Num(); Index += 3)
        {
            const int32 A = Triangles[Index];
            const int32 B = Triangles[Index + 1];
            const int32 C = Triangles[Index + 2];
            const FVector Face = (Vertices[C] - Vertices[A]).Cross(Vertices[B] - Vertices[A]);
            Normals[A] += Face;
            Normals[B] += Face;
            Normals[C] += Face;
        }
        for (FVector& Normal : Normals)
        {
            Normal = Normal.GetSafeNormal(UE_SMALL_NUMBER, DefaultNormal);
        }
    }
};
}

UProceduralMeshComponent* USoyCupLiquidComponent::CreateVisual(FName Name, USceneComponent* Parent)
{
    UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(GetOwner(), Name, RF_Transient);
    GetOwner()->AddInstanceComponent(Mesh);
    if (Parent)
    {
        Mesh->SetupAttachment(Parent);
        // The cavity already incorporates the mesh scale when building vertices.
        Mesh->SetUsingAbsoluteScale(true);
    }
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetGenerateOverlapEvents(false);
    Mesh->SetCastShadow(false);
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->SetVisibility(false);
    Mesh->SetMaterial(0, LiquidMaterial);
    Mesh->SetMaterial(1, LiquidMaterial);
    Mesh->RegisterComponent();
    return Mesh;
}

void USoyCupLiquidComponent::Initialize(USceneComponent& CupBody)
{
    SurfaceMesh = CreateVisual(TEXT("SoyFreeSurface"), &CupBody);
    SurfaceMesh->bUseAttachParentBound = true;
    SpillMesh = CreateVisual(TEXT("SoySpillEffects"), nullptr);
    Drops.Reserve(MaxDrops);
    SprayRandom.Initialize(GetOwner()->GetUniqueID());
}

USoyCupLiquidComponent::FCavity USoyCupLiquidComponent::GetCavity(const FVector& Scale) const
{
    const FVector2D Floor(FMath::Max(InteriorFloor.X, 0.1), InteriorFloor.Y);
    const FVector2D Rim(FMath::Max(InteriorRim.X, 0.1), FMath::Max(InteriorRim.Y, Floor.Y + 0.2));
    const FVector SafeScale = Scale.GetAbs().ComponentMax(FVector(0.01));
    return FCavity(Floor, Rim, FMath::Clamp(Headspace, 0.05, Rim.Y - Floor.Y - 0.05), SafeScale);
}

void USoyCupLiquidComponent::SyncFill(USceneComponent* CupBody, double AmountMl)
{
    if (!CupBody || (AmountMl <= 0.0 && !SurfaceMesh))
    {
        return;
    }
    if (!SurfaceMesh)
    {
        Initialize(*CupBody);
    }
    if (AmountMl <= 0.0)
    {
        SurfaceMesh->SetVisibility(false);
        SurfaceCenter = FVector(0, 0, InteriorFloor.Y * FMath::Abs(CupBody->GetComponentScale().Z));
        RenderedAmount = 0.0;
        return;
    }
    const FTransform& Transform = CupBody->GetComponentTransform();
    const FVector Scale = Transform.GetScale3D();
    if (AmountMl != RenderedAmount || !Scale.Equals(LastSurfaceScale))
    {
        const FVector LocalUp = Transform.InverseTransformVectorNoScale(
            (FVector::UpVector + EffectiveTilt).GetSafeNormal());
        const FCavity Cavity = GetCavity(Scale);
        const FSection Section(Cavity, LocalUp);
        BuildSurface(Section, Section.Solve(AmountMl), AmountMl);
        LastSurfaceScale = Scale;
    }
}

FVector USoyCupLiquidComponent::GetSurfaceLocation(USceneComponent* CupBody) const
{
    if (!CupBody)
    {
        return FVector::ZeroVector;
    }
    if (RenderedAmount <= 0.0)
    {
        return CupBody->GetComponentTransform().TransformPosition(FVector(0, 0, InteriorFloor.Y));
    }
    return CupBody->GetComponentTransform().TransformPositionNoScale(SurfaceCenter);
}

double USoyCupLiquidComponent::Simulate(USceneComponent* CupBody, double AmountMl, double DeltaSeconds)
{
    if (!CupBody || DeltaSeconds <= 0.0)
    {
        return AmountMl;
    }

    const FTransform Transform = CupBody->GetComponentTransform();
    const double StepTime = FMath::Min(DeltaSeconds, 0.10);
    const FVector Displacement = Transform.GetLocation() - LastTransform.GetLocation();
    const FQuat RotationDelta = (Transform.GetRotation() * LastTransform.GetRotation().Inverse()).GetNormalized();
    const bool bReset = !bHasMotionSample || Displacement.SizeSquared() > FMath::Square(30.0) || DeltaSeconds > 0.16;
    LastTransform = Transform;
    bHasMotionSample = true;
    if (AmountMl <= 0.0 || bReset)
    {
        LastVelocity = FVector::ZeroVector;
        LastAngularVelocity = FVector::ZeroVector;
        EffectiveTilt = FVector::ZeroVector;
        TiltVelocity = FVector::ZeroVector;
        Ripple = 0.0;
        RippleVelocity = 0.0;
    }
    else
    {
        const FVector Velocity = Displacement / StepTime;
        const FVector AngularVelocity = RotationDelta.ToRotationVector() / StepTime;
        const double Filter = 1.0 - FMath::Exp(-StepTime * 26.0);
        const FVector FilteredVelocity = FMath::Lerp(LastVelocity, Velocity, Filter);
        const FVector FilteredAngularVelocity = FMath::Lerp(LastAngularVelocity, AngularVelocity, Filter);
        const FVector AngularAcceleration = (FilteredAngularVelocity - LastAngularVelocity) / StepTime;
        const FVector Lever = Transform.TransformVector(FVector(0, 0, FMath::Lerp(InteriorFloor.Y, InteriorRim.Y, 0.3)));
        const FVector Acceleration = ((FilteredVelocity - LastVelocity) / StepTime
            + AngularAcceleration.Cross(Lever)) / Gravity;
        LastVelocity = FilteredVelocity;
        LastAngularVelocity = FilteredAngularVelocity;

        const FVector Target(FMath::Clamp(Acceleration.X, -1.15, 1.15),
            FMath::Clamp(Acceleration.Y, -1.15, 1.15), 0.0);
        const double Frequency = FMath::Lerp(15.0, 21.0, AmountMl / FullMl);
        const int32 Steps = FMath::CeilToInt(StepTime * 180.0);
        const double Dt = StepTime / Steps;
        for (int32 Index = 0; Index < Steps; ++Index)
        {
            TiltVelocity += ((Target - EffectiveTilt) * FMath::Square(Frequency) - TiltVelocity * 11.0) * Dt;
            EffectiveTilt += TiltVelocity * Dt;
            RippleVelocity += (FMath::Min(20.0, Target.Length() * 26.0 + FMath::Abs(Acceleration.Z) * 9.0)
                - Ripple * 108.0 - RippleVelocity * 8.0) * Dt;
            Ripple = FMath::Clamp(Ripple + RippleVelocity * Dt, 0.0, 0.22);
        }
        RipplePhase += StepTime * 19.0;
    }

    if (AmountMl <= 0.0)
    {
        SyncFill(CupBody, 0.0);
        if (SpillMesh && (Drops.Num() || SpillMesh->IsVisible()))
        {
            UpdateSpill(Transform, nullptr, 0.0, 0.0, StepTime);
        }
        return 0.0;
    }

    if (!SurfaceMesh)
    {
        Initialize(*CupBody);
    }
    const FVector LocalUp = Transform.InverseTransformVectorNoScale(
        (FVector::UpVector + EffectiveTilt).GetSafeNormal());
    const FVector Scale = Transform.GetScale3D();
    const bool bSettled = !bSurfaceTouchesRim && LocalUp.Equals(LastSurfaceNormal, 0.0008)
        && Ripple < 0.001 && AmountMl == RenderedAmount && Scale.Equals(LastSurfaceScale) && !SpillMesh->IsVisible();
    if (bSettled)
    {
        return AmountMl;
    }

    const FCavity Cavity = GetCavity(Scale);
    const FSection Section(Cavity, LocalUp);
    const double Plane = Section.Solve(AmountMl);
    const double Flow = Section.SpillRate(Plane);
    double Lost = FMath::Min(AmountMl, Flow * StepTime);
    if (Flow > 0.0 && AmountMl - Lost < 0.035)
    {
        Lost = AmountMl;
    }
    const double Remaining = AmountMl - Lost;
    if (Remaining > 0.0)
    {
        BuildSurface(Section, Lost > 0.0 ? Section.Solve(Remaining) : Plane, Remaining);
        LastSurfaceScale = Scale;
    }
    else
    {
        SyncFill(CupBody, 0.0);
    }
    UpdateSpill(Transform, &Section, Plane, Lost / StepTime, StepTime);
    return Remaining;
}

void USoyCupLiquidComponent::BuildSurface(const FSection& Section, double Plane, double AmountMl)
{
    const FVector& Normal = Section.Normal;
    const FCavity& Cavity = Section.Cavity;
    const double FloorZ = Cavity.FloorZ;
    const double LipZ = Cavity.LipZ;
    TArray<FVector, TInlineAllocator<WallSides * 3>> Cut;
    const auto Intersect = [&](const FVector& A, const FVector& B, double HeightA, double HeightB)
    {
        if ((HeightA <= Plane) != (HeightB <= Plane))
        {
            Cut.Add(FMath::Lerp(A, B, (Plane - HeightA) / (HeightB - HeightA)));
        }
    };
    for (int32 Index = 0; Index < WallSides; ++Index)
    {
        const int32 Next = (Index + 1) % WallSides;
        Intersect(Cavity.Bottom[Index], Cavity.Rim[Index], Section.BottomHeights[Index], Section.RimHeights[Index]);
        Intersect(Cavity.Bottom[Index], Cavity.Bottom[Next], Section.BottomHeights[Index], Section.BottomHeights[Next]);
        Intersect(Cavity.Rim[Index], Cavity.Rim[Next], Section.RimHeights[Index], Section.RimHeights[Next]);
    }
    if (Cut.IsEmpty())
    {
        SurfaceMesh->SetVisibility(false);
        SurfaceCenter = FVector(0, 0, FloorZ);
        return;
    }
    SurfaceCenter = FVector::ZeroVector;
    for (const FVector& Point : Cut)
    {
        SurfaceCenter += Point;
    }
    SurfaceCenter /= Cut.Num();

    FVector AxisX;
    FVector AxisY;
    Normal.FindBestAxisVectors(AxisX, AxisY);
    AxisY = Normal.Cross(AxisX);
    FVector BoundaryOffsets[SurfaceSides];
    FVector2D DiscUVs[SurfaceSides];
    for (int32 Index = 0; Index < SurfaceSides; ++Index)
    {
        const double Angle = 2.0 * UE_DOUBLE_PI * Index / SurfaceSides;
        const FVector2D Radial(FMath::Cos(Angle), FMath::Sin(Angle));
        const FVector Ray = Radial.X * AxisX + Radial.Y * AxisY;
        double Radius = 50.0;
        for (int32 Wall = 0; Wall < WallSides; ++Wall)
        {
            const double Outward = Cavity.WallNormal[Wall].Dot(Ray);
            if (Outward > UE_SMALL_NUMBER)
            {
                // Extend just into the solid wall so the surface meets its inside edge.
                const double Edge = Cavity.WallNormal[Wall].Dot(Cavity.Bottom[Wall] - SurfaceCenter) + 0.012;
                Radius = FMath::Min(Radius, Edge / Outward);
            }
        }
        if (Ray.Z > UE_SMALL_NUMBER)
        {
            Radius = FMath::Min(Radius, (LipZ - SurfaceCenter.Z) / Ray.Z);
        }
        else if (Ray.Z < -UE_SMALL_NUMBER)
        {
            Radius = FMath::Min(Radius, (FloorZ - SurfaceCenter.Z) / Ray.Z);
        }
        BoundaryOffsets[Index] = Ray * Radius;
        DiscUVs[Index] = Radial * 0.5;
    }
    FVisualMesh Surface;
    constexpr int32 VertexCount = 1 + SurfaceRings * SurfaceSides;
    Surface.Vertex(SurfaceCenter, FVector2D(0.5, 0.5));
    for (int32 Ring = 1; Ring <= SurfaceRings; ++Ring)
    {
        const double Fraction = static_cast<double>(Ring) / SurfaceRings;
        for (int32 Index = 0; Index < SurfaceSides; ++Index)
        {
            const int32 Vertex = Surface.Vertices.Num();
            const int32 Next = 1 + (Ring - 1) * SurfaceSides + (Index + 1) % SurfaceSides;
            Surface.Vertex(SurfaceCenter + BoundaryOffsets[Index] * Fraction,
                FVector2D(0.5, 0.5) + DiscUVs[Index] * Fraction,
                FMath::SmoothStep(0.68, 1.0, Fraction));
            if (Ring == 1)
            {
                Surface.Triangles.Append({0, Next, Vertex});
            }
            else
            {
                AddQuad(Surface.Triangles, Vertex - SurfaceSides, Vertex, Next, Next - SurfaceSides);
            }
        }
    }

    // Remove the area-weighted mean height so the animated waves preserve the solved volume.
    double Weight[VertexCount];
    double Height[VertexCount];
    double Integral = 0.0;
    double WindowArea = 0.0;
    for (int32 Index = 0; Index < VertexCount; ++Index)
    {
        const double Fraction = Index ? (1 + (Index - 1) / SurfaceSides) / static_cast<double>(SurfaceRings) : 0.0;
        Weight[Index] = 1.0 - FMath::Square(Fraction);
        const FVector Offset = Surface.Vertices[Index] - SurfaceCenter;
        const double StandingWave = FMath::Sin(Offset.Dot(AxisX) * 1.15 + RipplePhase)
            + 0.55 * FMath::Cos(Offset.Dot(AxisY) * 1.55 - RipplePhase * 0.81);
        Height[Index] = Weight[Index] * Ripple * StandingWave + 0.075 * FMath::SmoothStep(0.55, 0.96, Fraction);
        if (Index > VertexCount - SurfaceSides - 1)
        {
            // Leave the actual contact line at the cut, and form the meniscus inside it.
            Height[Index] = 0.0;
        }
    }
    for (int32 Index = 0; Index < Surface.Triangles.Num(); Index += 3)
    {
        const int32 A = Surface.Triangles[Index];
        const int32 B = Surface.Triangles[Index + 1];
        const int32 C = Surface.Triangles[Index + 2];
        const double Area = (Surface.Vertices[B] - Surface.Vertices[A]).Cross(
            Surface.Vertices[C] - Surface.Vertices[A]).Length();
        Integral += Area * (Height[A] + Height[B] + Height[C]);
        WindowArea += Area * (Weight[A] + Weight[B] + Weight[C]);
    }
    const double Mean = WindowArea > UE_SMALL_NUMBER ? Integral / WindowArea : 0.0;
    double Containment = 1.0;
    for (int32 Index = 0; Index <= VertexCount - SurfaceSides - 1; ++Index)
    {
        Height[Index] -= Mean * Weight[Index];
        const FVector& Position = Surface.Vertices[Index];
        const FVector Offset = Normal * Height[Index];
        if (Offset.Z > UE_SMALL_NUMBER)
        {
            Containment = FMath::Min(Containment, (LipZ - Position.Z) / Offset.Z);
        }
        else if (Offset.Z < -UE_SMALL_NUMBER)
        {
            Containment = FMath::Min(Containment, (FloorZ - Position.Z) / Offset.Z);
        }
        for (int32 Wall = 0; Wall < WallSides; ++Wall)
        {
            const double Outward = Cavity.WallNormal[Wall].Dot(Offset);
            if (Outward > UE_SMALL_NUMBER)
            {
                Containment = FMath::Min(Containment,
                    Cavity.WallNormal[Wall].Dot(Cavity.Bottom[Wall] - Position) / Outward);
            }
        }
    }
    for (int32 Index = 0; Index < VertexCount; ++Index)
    {
        Surface.Vertices[Index] += Normal * (Height[Index] * FMath::Clamp(Containment, 0.0, 1.0));
    }
    Surface.CalculateNormals(Normal);
    Surface.Commit(*SurfaceMesh, 0);

    // During a pour, close the wet part of the opening so an inverted cup has a visible sheet of liquid.
    TArray<FVector, TInlineAllocator<WallSides + 2>> Opening;
    ClipFace(MakeArrayView(Cavity.Rim), MakeArrayView(Section.RimHeights), Plane, Opening);
    bSurfaceTouchesRim = Opening.Num() >= 3;
    if (bSurfaceTouchesRim)
    {
        FVisualMesh Sheet;
        for (int32 Index = 0; Index < WallSides + 2; ++Index)
        {
            const FVector Point = Opening[FMath::Min(Index, Opening.Num() - 1)];
            Sheet.Vertex(Point - FVector(0, 0, 0.003),
                FVector2D(0.5 + Point.X / (2.0 * Cavity.Rim[0].X),
                    0.5 + Point.Y / (2.0 * Cavity.Rim[WallSides / 4].Y)), 0.4);
            Sheet.Normals.Add(FVector::UpVector);
            if (Index >= 2)
            {
                Sheet.Triangles.Append({0, Index, Index - 1});
            }
        }
        Sheet.Commit(*SurfaceMesh, 1);
    }
    else
    {
        SurfaceMesh->SetMeshSectionVisible(1, false);
    }
    RenderedAmount = AmountMl;
    LastSurfaceNormal = Normal;
    SurfaceMesh->SetVisibility(true);
}

void USoyCupLiquidComponent::UpdateSpill(const FTransform& CupTransform, const FSection* Section,
    double Plane, double FlowMlPerSecond, double DeltaSeconds)
{
    FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(SoyMilkSpill), false, GetOwner());
    UWorld* World = GetWorld();
    const FVector Fall(0, 0, -Gravity);
    for (int32 Index = Drops.Num() - 1; Index >= 0; --Index)
    {
        FSpillDrop& Drop = Drops[Index];
        const FVector Previous = Drop.Position;
        Drop.Position += Drop.Velocity * DeltaSeconds + 0.5 * Fall * FMath::Square(DeltaSeconds);
        Drop.Velocity += Fall * DeltaSeconds;
        Drop.Life -= DeltaSeconds;
        if (Drop.Life <= 0.0 || World->LineTraceTestByChannel(Previous, Drop.Position, ECC_WorldStatic, TraceParams))
        {
            Drops.RemoveAtSwap(Index, EAllowShrinking::No);
        }
    }

    constexpr double VisibleFlow = 0.35;
    const bool bPouring = Section && FlowMlPerSecond > VisibleFlow;
    const FVector Origin = CupTransform.GetLocation();
    FVector Source = Origin;
    FVector Launch = FVector::ZeroVector;
    FVector LipTangent = FVector::RightVector;
    double Width = 0.0;
    double Flight = 0.0;
    if (bPouring)
    {
        const FCavity& Cavity = Section->Cavity;
        const FVector& Normal = Section->Normal;
        const FVector Downhill = FVector(-Normal.X, -Normal.Y, 0).GetSafeNormal();
        const double OpeningWeight = FMath::SmoothStep(0.42, 0.98, -Normal.Z);
        double RimRadius = TNumericLimits<double>::Max();
        for (int32 Wall = 0; Wall < WallSides; ++Wall)
        {
            const FVector WallOut(Cavity.WallNormal[Wall].X, Cavity.WallNormal[Wall].Y, 0);
            const double Outward = WallOut.Dot(Downhill);
            if (Outward > UE_SMALL_NUMBER)
            {
                RimRadius = FMath::Min(RimRadius, WallOut.Dot(Cavity.Rim[Wall]) / Outward);
            }
        }
        if (Downhill.IsNearlyZero())
        {
            RimRadius = 0.0;
        }
        const FVector LipCenter(0, 0, Cavity.LipZ);
        Source = CupTransform.TransformPositionNoScale(LipCenter - FVector(0, 0, 0.045)
            + Downhill * (RimRadius - 0.16) * (1.0 - OpeningWeight));
        const FVector WorldOut = CupTransform.TransformVectorNoScale(Downhill);
        const FVector MouthAxis = CupTransform.GetUnitAxis(EAxis::Z);
        LipTangent = MouthAxis.Cross(WorldOut).GetSafeNormal(UE_SMALL_NUMBER, CupTransform.GetUnitAxis(EAxis::Y));
        const double Head = FMath::Max(0.02, Plane - (LipCenter + Downhill * RimRadius).Dot(Normal));
        const double Speed = FMath::Clamp(FMath::Sqrt(2.0 * Gravity * Head), 20.0, 125.0);
        // Carry the jet over the rolled lip before gravity bends it downwards.
        Launch = (WorldOut * (1.0 - OpeningWeight) + MouthAxis * (0.65 + OpeningWeight)).GetSafeNormal() * Speed
            + LastVelocity.GetClampedToMaxSize(160.0);
        Width = FMath::Clamp(FMath::Sqrt(FlowMlPerSecond / (UE_DOUBLE_PI * Cavity.MlPerCubicCm * Speed)), 0.055, 1.8);
        Flight = FMath::Lerp(0.075, 0.18, FMath::SmoothStep(6.0, 155.0, FlowMlPerSecond));
        FVector Previous = Source;
        FHitResult JetImpact;
        for (int32 Ring = 1; Ring < JetRings; ++Ring)
        {
            const double Time = Flight * Ring / (JetRings - 1);
            const FVector Position = Source + Launch * Time + 0.5 * Fall * FMath::Square(Time);
            if (World->LineTraceSingleByChannel(JetImpact, Previous, Position, ECC_WorldStatic, TraceParams))
            {
                Flight *= (Ring - 1 + JetImpact.Time) / (JetRings - 1);
                break;
            }
            Previous = Position;
        }

        DropBudget += FMath::Lerp(5.0, 50.0, FMath::SmoothStep(0.5, 130.0, FlowMlPerSecond)) * DeltaSeconds;
        const int32 Count = FMath::FloorToInt(DropBudget);
        DropBudget -= Count;
        for (int32 Index = 0; Index < Count && Drops.Num() < MaxDrops; ++Index)
        {
            if (JetImpact.bBlockingHit && SprayRandom.FRand() < 0.65f)
            {
                const FVector SurfaceNormal = JetImpact.ImpactNormal;
                const FVector Radial = FVector::VectorPlaneProject(SprayRandom.VRand(), SurfaceNormal).GetSafeNormal();
                Drops.Add({JetImpact.ImpactPoint + SurfaceNormal * 0.15,
                    SurfaceNormal * SprayRandom.FRandRange(12.0f, 37.0f) + Radial * SprayRandom.FRandRange(16.0f, 45.0f),
                    Width * SprayRandom.FRandRange(0.08f, 0.20f), 0.24});
                continue;
            }
            const double Time = Flight * SprayRandom.FRandRange(0.62f, 0.99f);
            const FVector Spread = SprayRandom.VRand() * SprayRandom.FRandRange(6.0f, 22.0f);
            Drops.Add({Source + Launch * Time + 0.5 * Fall * FMath::Square(Time),
                Launch + Fall * Time + Spread, Width * SprayRandom.FRandRange(0.17f, 0.46f), 0.48});
        }
    }
    else
    {
        DropBudget = 0.0;
    }
    if (!bPouring && Drops.IsEmpty())
    {
        SpillMesh->SetVisibility(false);
        return;
    }

    // Keep a fixed vertex count so the render thread can reuse the section's buffers.
    SpillMesh->SetWorldLocation(Origin);
    FVisualMesh Spill;
    for (int32 Ring = 0; Ring < JetRings; ++Ring)
    {
        const double Fraction = static_cast<double>(Ring) / (JetRings - 1);
        const double Time = Flight * Fraction;
        const FVector Center = Source - Origin + Launch * Time + 0.5 * Fall * FMath::Square(Time);
        const FVector Direction = (Launch + Fall * Time).GetSafeNormal(UE_SMALL_NUMBER, -FVector::UpVector);
        const FVector Side = FVector::VectorPlaneProject(LipTangent, Direction).GetSafeNormal(
            UE_SMALL_NUMBER, FVector::VectorPlaneProject(FVector::ForwardVector, Direction).GetSafeNormal());
        const FVector Depth = Direction.Cross(Side);
        const double Neck = 1.0 - FMath::SmoothStep(0.68, 1.0, Fraction);
        const double Taper = FMath::Lerp(1.08, 0.72, Fraction) * Neck;
        const double Pulse = 1.0 + 0.10 * Fraction * FMath::Sin(Fraction * 24.0 - World->GetTimeSeconds() * 34.0);
        for (int32 Index = 0; Index < JetSides; ++Index)
        {
            const double Angle = 2.0 * UE_DOUBLE_PI * Index / JetSides;
            const FVector Radius = Side * FMath::Cos(Angle)
                + Depth * FMath::Sin(Angle) * FMath::Lerp(0.30, 0.75, Fraction);
            const int32 Current = Spill.Vertices.Num();
            const int32 Next = Ring * JetSides + (Index + 1) % JetSides;
            Spill.Vertex(Center + Radius * Width * Taper * Pulse, FVector2D(Index / static_cast<double>(JetSides), Fraction));
            if (Ring)
            {
                AddQuad(Spill.Triangles, Current - JetSides, Next - JetSides, Next, Current);
            }
        }
    }
    const int32 Inlet = Spill.Vertices.Num();
    Spill.Vertex(Source - Origin, FVector2D(0.5, 0.5));
    for (int32 Index = 0; Index < JetSides; ++Index)
    {
        Spill.Triangles.Append({Inlet, Index, (Index + 1) % JetSides});
    }

    for (int32 Index = 0; Index < MaxDrops; ++Index)
    {
        const bool bActive = Index < Drops.Num();
        const FVector Center = bActive ? Drops[Index].Position - Origin : FVector::ZeroVector;
        const FVector Axis = bActive ? Drops[Index].Velocity.GetSafeNormal() : FVector::UpVector;
        const double Radius = bActive ? Drops[Index].Radius : 0.0;
        FVector Side;
        FVector Depth;
        Axis.FindBestAxisVectors(Side, Depth);
        Depth = Axis.Cross(Side);
        const int32 Base = Spill.Vertices.Num();
        Spill.Vertex(Center + Axis * Radius * 1.7, FVector2D(0.5, 0));
        Spill.Vertex(Center - Axis * Radius * 1.7, FVector2D(0.5, 1));
        for (int32 Corner = 0; Corner < JetSides; ++Corner)
        {
            const double Angle = 2.0 * UE_DOUBLE_PI * Corner / JetSides;
            Spill.Vertex(Center + (Side * FMath::Cos(Angle) + Depth * FMath::Sin(Angle)) * Radius,
                FVector2D(Corner / static_cast<double>(JetSides), 0.5));
            const int32 A = Base + 2 + Corner;
            const int32 B = Base + 2 + (Corner + 1) % JetSides;
            Spill.Triangles.Append({Base, B, A, Base + 1, A, B});
        }
    }
    Spill.CalculateNormals(FVector::UpVector);
    Spill.Commit(*SpillMesh, 0);
    SpillMesh->SetVisibility(true);
}
