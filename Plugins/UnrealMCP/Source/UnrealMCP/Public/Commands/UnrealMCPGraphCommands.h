#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

class FUnrealMCPGraphCommands
{
public:
    static TSharedPtr<FJsonObject> Handle(const TSharedPtr<FJsonObject>& Params);
};
