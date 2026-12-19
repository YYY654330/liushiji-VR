#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "SoyCupLiquidComponent.generated.h"

class UMaterialInterface;
class UProceduralMeshComponent;
class USceneComponent;

UCLASS(ClassGroup=(Cooking), meta=(BlueprintSpawnableComponent))
class LIUSHIJILIQUID_API USoyCupLiquidComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, Category="Soy Cup")
    TObjectPtr<UMaterialInterface> LiquidMaterial;

    // Radius (X) and height (Y) in the unscaled cup mesh's local centimeters.
    UPROPERTY(EditAnywhere, Category="Soy Cup")
    FVector2D InteriorFloor = FVector2D(1.90, 0.606);

    UPROPERTY(EditAnywhere, Category="Soy Cup")
    FVector2D InteriorRim = FVector2D(2.56, 7.345583);

    UPROPERTY(EditAnywhere, Category="Soy Cup", meta=(ClampMin="0.05"))
    double Headspace = 0.36;

    UFUNCTION(BlueprintCallable, Category="Soy Cup")
    void SyncFill(USceneComponent* CupBody, double AmountMl);

    UFUNCTION(BlueprintCallable, Category="Soy Cup")
    double Simulate(USceneComponent* CupBody, double AmountMl, double DeltaSeconds);

    UFUNCTION(BlueprintPure, Category="Soy Cup")
    FVector GetSurfaceLocation(USceneComponent* CupBody) const;

private:
    struct FCavity;
    struct FSection;

    struct FSpillDrop
    {
        FVector Position;
        FVector Velocity;
        double Radius;
        double Life;
    };

    void Initialize(USceneComponent& CupBody);
    UProceduralMeshComponent* CreateVisual(FName Name, USceneComponent* Parent);
    FCavity GetCavity(const FVector& Scale) const;
    void BuildSurface(const FSection& Section, double Plane, double AmountMl);
    void UpdateSpill(const FTransform& CupTransform, const FSection* Section, double Plane,
        double FlowMlPerSecond, double DeltaSeconds);

    UPROPERTY(Transient)
    TObjectPtr<UProceduralMeshComponent> SurfaceMesh;

    UPROPERTY(Transient)
    TObjectPtr<UProceduralMeshComponent> SpillMesh;

    TArray<FSpillDrop> Drops;
    FTransform LastTransform;
    FVector LastVelocity = FVector::ZeroVector;
    FVector LastAngularVelocity = FVector::ZeroVector;
    FVector EffectiveTilt = FVector::ZeroVector;
    FVector TiltVelocity = FVector::ZeroVector;
    FVector SurfaceCenter = FVector::ZeroVector;
    FVector LastSurfaceNormal = FVector::ZeroVector;
    FVector LastSurfaceScale = FVector::ZeroVector;
    FRandomStream SprayRandom;
    double Ripple = 0.0;
    double RippleVelocity = 0.0;
    double RipplePhase = 0.0;
    double DropBudget = 0.0;
    double RenderedAmount = -1.0;
    bool bHasMotionSample = false;
    bool bSurfaceTouchesRim = false;
};
