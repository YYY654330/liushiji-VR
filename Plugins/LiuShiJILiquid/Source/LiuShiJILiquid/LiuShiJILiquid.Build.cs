using UnrealBuildTool;

public class LiuShiJILiquid : ModuleRules
{
    public LiuShiJILiquid(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
        PrivateDependencyModuleNames.Add("ProceduralMeshComponent");
    }
}
