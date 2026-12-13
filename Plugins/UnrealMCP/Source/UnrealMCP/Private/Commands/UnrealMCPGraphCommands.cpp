#include "Commands/UnrealMCPGraphCommands.h"
#include "Commands/UnrealMCPCommonUtils.h"
#include "Editor.h"
#include "EditorAssetLibrary.h"
#include "Engine/Blueprint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphPin.h"
#include "EdGraphSchema_K2.h"
#include "K2Node_CallFunction.h"
#include "K2Node_EnumEquality.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_InputKey.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_MacroInstance.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "KismetCompiler.h"
#include "ScopedTransaction.h"
#include "UObject/UnrealType.h"
#include "UObject/Script.h"
#include "UObject/StructOnScope.h"
#include "WidgetBlueprint.h"
#include "WidgetBlueprintFactory.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/UserWidget.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Border.h"
#include "Components/TextBlock.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Misc/PackageName.h"

namespace
{
TSharedPtr<FJsonObject> GraphCommandError(const FString& Message)
{
    return FUnrealMCPCommonUtils::CreateErrorResponse(Message);
}

FString ValueOf(UObject* Object, FProperty* Property)
{
    FString Value;
    if (Object && Property)
    {
        Property->ExportText_InContainer(0, Value, Object, Object, Object, PPF_None);
    }
    return Value;
}

TSharedPtr<FJsonObject> Snapshot(UObject* Object, UBlueprint* BP)
{
    TSharedPtr<FJsonObject> Values = MakeShared<FJsonObject>();
    for (const FBPVariableDescription& Var : BP->NewVariables)
    {
        Values->SetStringField(Var.VarName.ToString(),
            ValueOf(Object, Object->GetClass()->FindPropertyByName(Var.VarName)));
    }
    return Values;
}

UEdGraph* GraphNamed(UBlueprint* BP, const FString& Name)
{
    TArray<UEdGraph*> Graphs;
    BP->GetAllGraphs(Graphs);
    for (UEdGraph* Graph : Graphs)
    {
        if (Graph && Graph->GetName() == Name) { return Graph; }
    }
    return nullptr;
}

UEdGraphNode* NodeNamed(UBlueprint* BP, const FString& Id, const TMap<FString, UEdGraphNode*>& NewNodes)
{
    if (UEdGraphNode* const* Found = NewNodes.Find(Id)) { return *Found; }
    if (Id.EndsWith(TEXT("::entry")))
    {
        if (UEdGraph* Graph = GraphNamed(BP, Id.LeftChop(7)))
        {
            for (UEdGraphNode* Node : Graph->Nodes)
            { if (Cast<UK2Node_FunctionEntry>(Node)) { return Node; } }
        }
        return nullptr;
    }
    TArray<UEdGraph*> Graphs;
    BP->GetAllGraphs(Graphs);
    for (UEdGraph* Graph : Graphs)
    {
        for (UEdGraphNode* Node : Graph->Nodes)
        {
            if (Node && (Node->NodeGuid.ToString() == Id || Node->GetName() == Id)) { return Node; }
        }
    }
    return nullptr;
}

FEdGraphPinType PinTypeFromJson(const TSharedPtr<FJsonObject>& Description)
{
    FEdGraphPinType Type;
    Type.PinCategory = FName(*Description->GetStringField(TEXT("type")));
    FString Subcategory, ObjectPath;
    if (Description->TryGetStringField(TEXT("subcategory"), Subcategory))
    { Type.PinSubCategory = FName(*Subcategory); }
    if (Description->TryGetStringField(TEXT("type_object"), ObjectPath))
    { Type.PinSubCategoryObject = LoadObject<UObject>(nullptr, *ObjectPath); }
    return Type;
}

void InstallNode(UEdGraph* Graph, UEdGraphNode* Node, const TSharedPtr<FJsonObject>& Op)
{
    Node->NodePosX = Op->HasField(TEXT("x")) ? Op->GetIntegerField(TEXT("x")) : 0;
    Node->NodePosY = Op->HasField(TEXT("y")) ? Op->GetIntegerField(TEXT("y")) : 0;
    Graph->AddNode(Node, false, false);
    Node->CreateNewGuid();
    Node->PostPlacedNewNode();
    Node->AllocateDefaultPins();
}

TSharedPtr<FJsonObject> Inspect(UBlueprint* BP)
{
    TSharedPtr<FJsonObject> Result = MakeShared<FJsonObject>();
    Result->SetStringField(TEXT("path"), BP->GetPathName());
    Result->SetBoolField(TEXT("dirty"), BP->GetOutermost()->IsDirty());
    Result->SetNumberField(TEXT("compile_status"), static_cast<int32>(BP->Status));
    UObject* CDO = BP->GeneratedClass ? BP->GeneratedClass->GetDefaultObject() : nullptr;
    TArray<TSharedPtr<FJsonValue>> Vars;
    for (const FBPVariableDescription& Var : BP->NewVariables)
    {
        auto V = MakeShared<FJsonObject>();
        V->SetStringField(TEXT("name"), Var.VarName.ToString());
        V->SetStringField(TEXT("type"), Var.VarType.PinCategory.ToString());
        V->SetStringField(TEXT("subcategory"), Var.VarType.PinSubCategory.ToString());
        V->SetStringField(TEXT("type_object"), GetPathNameSafe(Var.VarType.PinSubCategoryObject.Get()));
        V->SetStringField(TEXT("default"), CDO ? ValueOf(CDO, BP->GeneratedClass->FindPropertyByName(Var.VarName)) : Var.DefaultValue);
        if (UEnum* Enum = Cast<UEnum>(Var.VarType.PinSubCategoryObject.Get()))
        {
            TArray<TSharedPtr<FJsonValue>> Entries;
            for (int32 I = 0; I < Enum->NumEnums(); ++I)
            {
                auto E = MakeShared<FJsonObject>();
                E->SetStringField(TEXT("name"), Enum->GetNameStringByIndex(I));
                E->SetStringField(TEXT("display"), Enum->GetDisplayNameTextByIndex(I).ToString());
                E->SetNumberField(TEXT("value"), Enum->GetValueByIndex(I));
                Entries.Add(MakeShared<FJsonValueObject>(E));
            }
            V->SetArrayField(TEXT("entries"), Entries);
        }
        Vars.Add(MakeShared<FJsonValueObject>(V));
    }
    Result->SetArrayField(TEXT("variables"), Vars);
    Result->SetStringField(TEXT("auto_receive_input"), CDO ? ValueOf(CDO, BP->GeneratedClass->FindPropertyByName(TEXT("AutoReceiveInput"))) : TEXT(""));
    TArray<UEdGraph*> Graphs;
    BP->GetAllGraphs(Graphs);
    TArray<TSharedPtr<FJsonValue>> GraphJson;
    for (UEdGraph* Graph : Graphs)
    {
        auto G = MakeShared<FJsonObject>();
        G->SetStringField(TEXT("name"), Graph->GetName());
        TArray<TSharedPtr<FJsonValue>> Nodes;
        for (UEdGraphNode* Node : Graph->Nodes)
        {
            if (!Node) { continue; }
            auto N = MakeShared<FJsonObject>();
            N->SetStringField(TEXT("id"), Node->NodeGuid.ToString());
            N->SetStringField(TEXT("name"), Node->GetName());
            N->SetStringField(TEXT("class"), Node->GetClass()->GetName());
            N->SetStringField(TEXT("title"), Node->GetNodeTitle(ENodeTitleType::ListView).ToString());
            N->SetStringField(TEXT("comment"), Node->NodeComment);
            N->SetNumberField(TEXT("x"), Node->NodePosX);
            N->SetNumberField(TEXT("y"), Node->NodePosY);
            if (UK2Node_CallFunction* Call = Cast<UK2Node_CallFunction>(Node))
            { N->SetStringField(TEXT("function"), Call->FunctionReference.GetMemberName().ToString()); }
            if (UK2Node_InputKey* Key = Cast<UK2Node_InputKey>(Node))
            { N->SetStringField(TEXT("key"), Key->InputKey.ToString()); }
            TArray<TSharedPtr<FJsonValue>> Pins;
            for (UEdGraphPin* Pin : Node->Pins)
            {
                if (!Pin) { continue; }
                auto P = MakeShared<FJsonObject>();
                P->SetStringField(TEXT("name"), Pin->PinName.ToString());
                P->SetStringField(TEXT("direction"), Pin->Direction == EGPD_Input ? TEXT("in") : TEXT("out"));
                P->SetStringField(TEXT("type"), Pin->PinType.PinCategory.ToString());
                P->SetStringField(TEXT("type_object"), GetPathNameSafe(Pin->PinType.PinSubCategoryObject.Get()));
                P->SetStringField(TEXT("default"), Pin->DefaultValue);
                P->SetStringField(TEXT("object"), GetPathNameSafe(Pin->DefaultObject));
                TArray<TSharedPtr<FJsonValue>> Links;
                for (UEdGraphPin* Other : Pin->LinkedTo)
                {
                    if (!Other) { continue; }
                    auto L = MakeShared<FJsonObject>();
                    L->SetStringField(TEXT("node"), Other->GetOwningNode()->NodeGuid.ToString());
                    L->SetStringField(TEXT("pin"), Other->PinName.ToString());
                    Links.Add(MakeShared<FJsonValueObject>(L));
                }
                P->SetArrayField(TEXT("links"), Links);
                Pins.Add(MakeShared<FJsonValueObject>(P));
            }
            N->SetArrayField(TEXT("pins"), Pins);
            Nodes.Add(MakeShared<FJsonValueObject>(N));
        }
        G->SetArrayField(TEXT("nodes"), Nodes);
        GraphJson.Add(MakeShared<FJsonValueObject>(G));
    }
    Result->SetArrayField(TEXT("graphs"), GraphJson);
    TArray<TSharedPtr<FJsonValue>> Instances;
    if (GEditor && GEditor->GetEditorWorldContext().World() && BP->GeneratedClass)
    {
        for (TActorIterator<AActor> It(GEditor->GetEditorWorldContext().World(), BP->GeneratedClass.Get()); It; ++It)
        {
            auto A = MakeShared<FJsonObject>();
            A->SetStringField(TEXT("actor"), It->GetActorLabel());
            A->SetObjectField(TEXT("values"), Snapshot(*It, BP));
            Instances.Add(MakeShared<FJsonValueObject>(A));
        }
    }
    Result->SetArrayField(TEXT("instances"), Instances);
    return Result;
}
}

TSharedPtr<FJsonObject> FUnrealMCPGraphCommands::Handle(const TSharedPtr<FJsonObject>& Params)
{
    FString Path, Action;
    if (!Params->TryGetStringField(TEXT("blueprint"), Path) || !Params->TryGetStringField(TEXT("action"), Action))
    { return GraphCommandError(TEXT("blueprint and action are required")); }
    if (Action == TEXT("create_order_hud"))
    {
        if (UEditorAssetLibrary::DoesAssetExist(Path)) { return GraphCommandError(TEXT("HUD asset already exists")); }
        UPackage* Package = CreatePackage(*Path);
        UWidgetBlueprintFactory* Factory = NewObject<UWidgetBlueprintFactory>();
        Factory->ParentClass = UUserWidget::StaticClass();
        const FString AssetName = FPackageName::GetLongPackageAssetName(Path);
        UWidgetBlueprint* WidgetBP = Cast<UWidgetBlueprint>(Factory->FactoryCreateNew(
            UWidgetBlueprint::StaticClass(), Package, FName(*AssetName), RF_Public | RF_Standalone, nullptr, GWarn));
        if (!WidgetBP) { return GraphCommandError(TEXT("Unable to create HUD")); }
        UCanvasPanel* Root = WidgetBP->WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("OrderCanvas"));
        WidgetBP->WidgetTree->RootWidget = Root;
        auto AddText = [&](const FName Name, const FString& Content, float X, float Y, float W, float H, int32 Size, FLinearColor Color)
        {
            UTextBlock* Text = WidgetBP->WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
            Text->SetText(FText::FromString(Content));
            FSlateFontInfo Font = Text->GetFont(); Font.Size = Size; Text->SetFont(Font);
            Text->SetColorAndOpacity(FSlateColor(Color));
            UCanvasPanelSlot* Slot = Root->AddChildToCanvas(Text);
            Slot->SetAnchors(FAnchors(0.5f, 0.0f));
            Slot->SetPosition(FVector2D(X, Y)); Slot->SetSize(FVector2D(W, H));
            return Text;
        };
        auto AddPanel = [&](const FName Name, float X)
        {
            UBorder* Panel = WidgetBP->WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
            Panel->SetBrushColor(FLinearColor(0.025f, 0.055f, 0.05f, 0.94f));
            UCanvasPanelSlot* Slot = Root->AddChildToCanvas(Panel);
            Slot->SetAnchors(FAnchors(0.5f, 0.0f));
            Slot->SetPosition(FVector2D(X, 28)); Slot->SetSize(FVector2D(340, 174));
        };
        AddPanel(TEXT("LeftPanel"), -350); AddPanel(TEXT("RightPanel"), 10);
        AddText(TEXT("LeftOrderBlock"), TEXT("左队 · 1号盘"), -332, 40, 310, 150, 22, FLinearColor(1.0f, 0.94f, 0.8f));
        AddText(TEXT("RightOrderBlock"), TEXT("右队 · 2号盘"), 28, 40, 310, 150, 22, FLinearColor(0.8f, 0.95f, 1.0f));
        AddText(TEXT("RevenueBlock"), TEXT("营业额：0 元"), -350, 210, 700, 40, 22, FLinearColor(1, 0.85f, 0.4f));
        AddText(TEXT("MessageBlock"), TEXT("正确交付后自动收款；取餐清盘后自动补单"), -350, 250, 800, 40, 17, FLinearColor::White);
        AddText(TEXT("DebugHint"), TEXT("测试键：3/4 模拟左/右正确交付　5/6 模拟左/右取餐清盘"), -350, 290, 850, 36, 15, FLinearColor(0.7f, 0.8f, 0.8f));
        FEdGraphPinType TextType; TextType.PinCategory = UEdGraphSchema_K2::PC_Text;
        for (const FName Name : {FName(TEXT("LeftText")), FName(TEXT("RightText")), FName(TEXT("RevenueText")), FName(TEXT("MessageText"))})
        { FBlueprintEditorUtils::AddMemberVariable(WidgetBP, Name, TextType); }
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(WidgetBP);
        FKismetEditorUtilities::CompileBlueprint(WidgetBP);
        const TPair<FName, FName> Fields[] = {
            {TEXT("LeftOrderBlock"), TEXT("LeftText")}, {TEXT("RightOrderBlock"), TEXT("RightText")},
            {TEXT("RevenueBlock"), TEXT("RevenueText")}, {TEXT("MessageBlock"), TEXT("MessageText")}};
        for (const auto& Pair : Fields)
        {
            FDelegateEditorBinding Binding;
            Binding.ObjectName = Pair.Key.ToString(); Binding.PropertyName = TEXT("Text");
            Binding.SourceProperty = Pair.Value; Binding.Kind = EBindingKind::Property;
            TArray<FFieldVariant> Chain;
            FProperty* BoundProperty = WidgetBP->GeneratedClass->FindPropertyByName(Pair.Value);
            if (!BoundProperty) { return GraphCommandError(TEXT("HUD binding property was not generated")); }
            Chain.Add(BoundProperty);
            Binding.SourcePath = FEditorPropertyPath(Chain);
            WidgetBP->Bindings.Add(Binding);
        }
        FAssetRegistryModule::AssetCreated(WidgetBP);
        FKismetEditorUtilities::CompileBlueprint(WidgetBP);
        WidgetBP->MarkPackageDirty();
        auto R = MakeShared<FJsonObject>();
        R->SetBoolField(TEXT("success"), WidgetBP->IsUpToDate());
        R->SetStringField(TEXT("path"), WidgetBP->GetPathName());
        return R;
    }
    UBlueprint* BP = FUnrealMCPCommonUtils::FindBlueprint(Path);
    if (!BP || !BP->GeneratedClass) { return GraphCommandError(TEXT("Blueprint not found or has no generated class")); }
    if (Action == TEXT("inspect")) { return Inspect(BP); }
    if (GEditor && GEditor->PlayWorld) { return GraphCommandError(TEXT("Stop PIE before authoring or isolated tests")); }
    if (Action == TEXT("expose_widgets"))
    {
        UWidgetBlueprint* WidgetBP = Cast<UWidgetBlueprint>(BP);
        const TArray<TSharedPtr<FJsonValue>>* Names = nullptr;
        if (!WidgetBP || !WidgetBP->WidgetTree || !Params->TryGetArrayField(TEXT("widgets"), Names))
        { return GraphCommandError(TEXT("Provide a widget blueprint and widget names")); }

        TArray<UWidget*> Widgets;
        for (const auto& Name : *Names)
        {
            UWidget* Widget = WidgetBP->WidgetTree->FindWidget(FName(*Name->AsString()));
            if (!Widget) { return GraphCommandError(TEXT("Widget not found: ") + Name->AsString()); }
            if (!Widget->bIsVariable) { Widgets.Add(Widget); }
        }
        TArray<FName> UnregisteredNames;
        WidgetBP->WidgetTree->ForEachWidget([&](UWidget* Widget)
        {
            if (!WidgetBP->WidgetVariableNameToGuidMap.Contains(Widget->GetFName()))
            { UnregisteredNames.Add(Widget->GetFName()); }
        });
        if (!Widgets.IsEmpty() || !UnregisteredNames.IsEmpty())
        {
            FScopedTransaction Transaction(NSLOCTEXT("UnrealMCP", "ExposeWidgets", "Expose widget variables"));
            WidgetBP->Modify();
            for (const FName& Name : UnregisteredNames)
            { WidgetBP->OnVariableAdded(Name); }
            for (UWidget* Widget : Widgets)
            {
                Widget->Modify();
                Widget->bIsVariable = true;
            }
            FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(WidgetBP);
        }
        auto R = MakeShared<FJsonObject>();
        R->SetNumberField(TEXT("exposed"), Widgets.Num());
        return R;
    }
    if (Action == TEXT("save"))
    {
        if (!BP->IsUpToDate()) { return GraphCommandError(TEXT("Compile successfully before saving")); }
        auto R = MakeShared<FJsonObject>();
        R->SetBoolField(TEXT("saved"), UEditorAssetLibrary::SaveLoadedAsset(BP, false));
        return R;
    }
    if (Action == TEXT("compile"))
    {
        FCompilerResultsLog Log;
        FKismetEditorUtilities::CompileBlueprint(BP, EBlueprintCompileOptions::None, &Log);
        auto R = MakeShared<FJsonObject>();
        R->SetBoolField(TEXT("success"), Log.NumErrors == 0 && BP->IsUpToDate());
        R->SetNumberField(TEXT("errors"), Log.NumErrors);
        R->SetNumberField(TEXT("warnings"), Log.NumWarnings);
        return R;
    }
    if (Action == TEXT("test"))
    {
        if (!BP->IsUpToDate()) { return GraphCommandError(TEXT("Compile before tests")); }
        UWorld* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
        if (!World) { return GraphCommandError(TEXT("Editor world unavailable")); }
        FActorSpawnParameters Spawn;
        Spawn.ObjectFlags = RF_Transient;
        Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        Spawn.bHideFromSceneOutliner = true;
        AActor* TestActor = World->SpawnActor<AActor>(BP->GeneratedClass.Get(), FTransform::Identity, Spawn);
        if (!TestActor) { return GraphCommandError(TEXT("Unable to spawn transient test actor")); }
        auto R = MakeShared<FJsonObject>();
        R->SetObjectField(TEXT("initial"), Snapshot(TestActor, BP));
        bool Passed = true;
        TArray<TSharedPtr<FJsonValue>> Results;
        const TArray<TSharedPtr<FJsonValue>>* Steps = nullptr;
        if (!Params->TryGetArrayField(TEXT("steps"), Steps))
        { World->DestroyActor(TestActor); return GraphCommandError(TEXT("steps required")); }
        for (const auto& StepValue : *Steps)
        {
            const auto Step = StepValue->AsObject();
            const TSharedPtr<FJsonObject>* SetValues = nullptr;
            if (Step->TryGetObjectField(TEXT("set"), SetValues))
            {
                for (const auto& Pair : (*SetValues)->Values)
                {
                    FProperty* Prop = TestActor->GetClass()->FindPropertyByName(FName(*Pair.Key));
                    if (!Prop || !Prop->ImportText_Direct(*Pair.Value->AsString(), Prop->ContainerPtrToValuePtr<void>(TestActor), TestActor, PPF_None))
                    { World->DestroyActor(TestActor); return GraphCommandError(TEXT("Invalid test setup property")); }
                }
            }
            FString Function;
            if (Step->TryGetStringField(TEXT("function"), Function))
            {
                UFunction* Fn = TestActor->FindFunction(FName(*Function));
                if (!Fn)
                { World->DestroyActor(TestActor); return GraphCommandError(TEXT("Test function missing")); }
                FStructOnScope Arguments(Fn);
                const TSharedPtr<FJsonObject>* Args = nullptr;
                if (Step->TryGetObjectField(TEXT("args"), Args))
                {
                    for (const auto& Pair : (*Args)->Values)
                    {
                        FProperty* Prop = Fn->FindPropertyByName(FName(*Pair.Key));
                        if (!Prop || !Prop->HasAnyPropertyFlags(CPF_Parm) || !Prop->ImportText_Direct(*Pair.Value->AsString(), Prop->ContainerPtrToValuePtr<void>(Arguments.GetStructMemory()), TestActor, PPF_None))
                        { World->DestroyActor(TestActor); return GraphCommandError(TEXT("Invalid function test argument")); }
                    }
                }
                FEditorScriptExecutionGuard Guard;
                TestActor->ProcessEvent(Fn, Arguments.GetStructMemory());
            }
            auto Values = Snapshot(TestActor, BP);
            bool StepPassed = true;
            const TSharedPtr<FJsonObject>* Expect = nullptr;
            if (Step->TryGetObjectField(TEXT("expect"), Expect))
            {
                for (const auto& Pair : (*Expect)->Values)
                {
                    FString Actual;
                    if (!Values->TryGetStringField(Pair.Key, Actual) || Actual != Pair.Value->AsString())
                    { StepPassed = false; }
                }
            }
            auto Item = MakeShared<FJsonObject>();
            Item->SetStringField(TEXT("function"), Function);
            Item->SetBoolField(TEXT("passed"), StepPassed);
            Item->SetObjectField(TEXT("values"), Values);
            Results.Add(MakeShared<FJsonValueObject>(Item));
            Passed &= StepPassed;
        }
        World->DestroyActor(TestActor);
        R->SetBoolField(TEXT("passed"), Passed);
        R->SetArrayField(TEXT("steps"), Results);
        return R;
    }
    if (Action != TEXT("edit")) { return GraphCommandError(TEXT("Unknown graph action")); }
    const TArray<TSharedPtr<FJsonValue>>* Operations = nullptr;
    if (!Params->TryGetArrayField(TEXT("operations"), Operations)) { return GraphCommandError(TEXT("operations required")); }
    FScopedTransaction Transaction(NSLOCTEXT("UnrealMCP", "EditGraph", "MCP edit Blueprint graph"));
    BP->Modify();
    TMap<FString, UEdGraphNode*> NewNodes;
    auto NodeIds = MakeShared<FJsonObject>();
    for (const auto& OpValue : *Operations)
    {
        auto Op = OpValue->AsObject();
        const FString Kind = Op->GetStringField(TEXT("op"));
        if (Kind == TEXT("variable"))
        {
            const FName Name(*Op->GetStringField(TEXT("name")));
            if (BP->GeneratedClass->FindPropertyByName(Name)) { return GraphCommandError(TEXT("Variable already exists")); }
            FString Default;
            Op->TryGetStringField(TEXT("value"), Default);
            if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, PinTypeFromJson(Op), Default))
            { return GraphCommandError(TEXT("Unable to add variable")); }
            continue;
        }
        if (Kind == TEXT("create_function"))
        {
            const FString Name = Op->GetStringField(TEXT("name"));
            if (GraphNamed(BP, Name)) { return GraphCommandError(TEXT("Function graph already exists")); }
            UEdGraph* NewGraph = FBlueprintEditorUtils::CreateNewGraph(BP, FName(*Name), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
            FBlueprintEditorUtils::AddFunctionGraph<UClass>(BP, NewGraph, true, nullptr);
            const TArray<TSharedPtr<FJsonValue>>* Inputs = nullptr;
            if (Op->TryGetArrayField(TEXT("inputs"), Inputs))
            {
                for (UEdGraphNode* Node : NewGraph->Nodes)
                {
                    if (auto Entry = Cast<UK2Node_FunctionEntry>(Node))
                    {
                        for (const auto& Input : *Inputs)
                        {
                            auto Desc = Input->AsObject();
                            Entry->CreateUserDefinedPin(FName(*Desc->GetStringField(TEXT("name"))), PinTypeFromJson(Desc), EGPD_Output);
                        }
                    }
                }
            }
            FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
            continue;
        }
        if (Kind == TEXT("clear_function") || Kind == TEXT("remove_function"))
        {
            UEdGraph* Graph = GraphNamed(BP, Op->GetStringField(TEXT("name")));
            if (!Graph) { return GraphCommandError(TEXT("Graph not found")); }
            if (Kind == TEXT("remove_function"))
            { FBlueprintEditorUtils::RemoveGraph(BP, Graph); }
            else
            {
                auto Nodes = Graph->Nodes;
                for (UEdGraphNode* Node : Nodes)
                {
                    if (!Cast<UK2Node_FunctionEntry>(Node))
                    { FBlueprintEditorUtils::RemoveNode(BP, Node, true); }
                }
            }
            FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
            continue;
        }
        if (Kind == TEXT("default"))
        {
            const FString Name = Op->GetStringField(TEXT("name"));
            const FString Value = Op->GetStringField(TEXT("value"));
            FProperty* Prop = BP->GeneratedClass->FindPropertyByName(FName(*Name));
            UObject* CDO = BP->GeneratedClass->GetDefaultObject();
            if (!Prop || !Prop->ImportText_Direct(*Value, Prop->ContainerPtrToValuePtr<void>(CDO), CDO, PPF_None))
            { return GraphCommandError(TEXT("Invalid property default")); }
            for (FBPVariableDescription& Var : BP->NewVariables)
            { if (Var.VarName == FName(*Name)) { Var.DefaultValue = Value; } }
            continue;
        }
        if (Kind == TEXT("add"))
        {
            UEdGraph* Graph = GraphNamed(BP, Op->GetStringField(TEXT("graph")));
            if (!Graph) { return GraphCommandError(TEXT("Graph not found")); }
            Graph->Modify();
            const FString Type = Op->GetStringField(TEXT("type"));
            UEdGraphNode* Node = nullptr;
            if (Type == TEXT("get") || Type == TEXT("set"))
            {
                const FName Var(*Op->GetStringField(TEXT("variable")));
                FString ExternalPath;
                UClass* Owner = BP->GeneratedClass.Get();
                const bool bExternal = Op->TryGetStringField(TEXT("owner_class"), ExternalPath);
                if (bExternal) { Owner = LoadObject<UClass>(nullptr, *ExternalPath); }
                if (!Owner || !Owner->FindPropertyByName(Var)) { return GraphCommandError(TEXT("Variable does not exist")); }
                UK2Node_Variable* Variable = Type == TEXT("get")
                    ? static_cast<UK2Node_Variable*>(NewObject<UK2Node_VariableGet>(Graph, NAME_None, RF_Transactional))
                    : static_cast<UK2Node_Variable*>(NewObject<UK2Node_VariableSet>(Graph, NAME_None, RF_Transactional));
                if (bExternal) { Variable->VariableReference.SetExternalMember(Var, Owner); }
                else { Variable->VariableReference.SetSelfMember(Var); }
                Node = Variable;
            }
            else if (Type == TEXT("branch")) { Node = NewObject<UK2Node_IfThenElse>(Graph, NAME_None, RF_Transactional); }
            else if (Type == TEXT("for_each"))
            {
                UBlueprint* Macros = LoadObject<UBlueprint>(nullptr, TEXT("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros"));
                UEdGraph* Macro = Macros ? GraphNamed(Macros, TEXT("ForEachLoop")) : nullptr;
                if (!Macro) { return GraphCommandError(TEXT("Standard ForEachLoop graph not found")); }
                auto Loop = NewObject<UK2Node_MacroInstance>(Graph, NAME_None, RF_Transactional);
                Loop->SetMacroGraph(Macro);
                Node = Loop;
            }
            else if (Type == TEXT("cast"))
            {
                auto CastNode = NewObject<UK2Node_DynamicCast>(Graph, NAME_None, RF_Transactional);
                CastNode->TargetType = LoadObject<UClass>(nullptr, *Op->GetStringField(TEXT("class")));
                if (!CastNode->TargetType) { return GraphCommandError(TEXT("Cast target class not found")); }
                CastNode->SetPurity(false);
                Node = CastNode;
            }
            else if (Type == TEXT("enum_equal")) { Node = NewObject<UK2Node_EnumEquality>(Graph, NAME_None, RF_Transactional); }
            else if (Type == TEXT("create_widget"))
            {
                UClass* NodeClass = LoadClass<UEdGraphNode>(nullptr, TEXT("/Script/UMGEditor.K2Node_CreateWidget"));
                if (NodeClass) { Node = NewObject<UEdGraphNode>(Graph, NodeClass, NAME_None, RF_Transactional); }
            }
            else if (Type == TEXT("event"))
            {
                Node = FUnrealMCPCommonUtils::CreateEventNode(Graph,
                    Op->GetStringField(TEXT("event")), FVector2D::ZeroVector);
                if (!Node) { return GraphCommandError(TEXT("Unable to create event node")); }
                // The common event helper installs and allocates the node itself.
                Node->NodePosX = Op->HasField(TEXT("x")) ? Op->GetIntegerField(TEXT("x")) : 0;
                Node->NodePosY = Op->HasField(TEXT("y")) ? Op->GetIntegerField(TEXT("y")) : 0;
                const FString Alias = Op->GetStringField(TEXT("id"));
                NewNodes.Add(Alias, Node);
                NodeIds->SetStringField(Alias, Node->NodeGuid.ToString());
                continue;
            }
            else if (Type == TEXT("key"))
            {
                auto Key = NewObject<UK2Node_InputKey>(Graph, NAME_None, RF_Transactional);
                Key->InputKey = FKey(FName(*Op->GetStringField(TEXT("key"))));
                Node = Key;
            }
            else if (Type == TEXT("call"))
            {
                const FString Function = Op->GetStringField(TEXT("function"));
                const FString ClassPath = Op->GetStringField(TEXT("class"));
                UClass* Class = ClassPath == TEXT("self") ? BP->GeneratedClass.Get() : LoadObject<UClass>(nullptr, *ClassPath);
                UFunction* Fn = Class ? Class->FindFunctionByName(FName(*Function)) : nullptr;
                if (!Fn) { return GraphCommandError(TEXT("Function not found")); }
                auto Call = NewObject<UK2Node_CallFunction>(Graph, NAME_None, RF_Transactional);
                if (ClassPath == TEXT("self")) { Call->FunctionReference.SetSelfMember(FName(*Function)); }
                else { Call->SetFromFunction(Fn); }
                Node = Call;
            }
            if (!Node) { return GraphCommandError(TEXT("Unknown node type")); }
            InstallNode(Graph, Node, Op);
            if (Op->HasField(TEXT("comment"))) { Node->NodeComment = Op->GetStringField(TEXT("comment")); }
            const FString Alias = Op->GetStringField(TEXT("id"));
            NewNodes.Add(Alias, Node);
            NodeIds->SetStringField(Alias, Node->NodeGuid.ToString());
            continue;
        }
        UEdGraphNode* Node = NodeNamed(BP, Op->GetStringField(TEXT("node")), NewNodes);
        if (!Node) { return GraphCommandError(TEXT("Node not found")); }
        Node->Modify();
        if (Kind == TEXT("remove_node"))
        { FBlueprintEditorUtils::RemoveNode(BP, Node, true); continue; }
        if (Kind == TEXT("move"))
        {
            Node->NodePosX = Op->GetIntegerField(TEXT("x"));
            Node->NodePosY = Op->GetIntegerField(TEXT("y"));
            continue;
        }
        UEdGraphPin* Pin = Node->FindPin(FName(*Op->GetStringField(TEXT("pin"))));
        if (!Pin) { return GraphCommandError(TEXT("Pin not found")); }
        if (Kind == TEXT("pin"))
        {
            Node->GetGraph()->GetSchema()->TrySetDefaultValue(*Pin, Op->GetStringField(TEXT("value")));
        }
        else if (Kind == TEXT("pin_object"))
        {
            UObject* Object = LoadObject<UObject>(nullptr, *Op->GetStringField(TEXT("value")));
            if (!Object) { return GraphCommandError(TEXT("Pin default object not found")); }
            Node->GetGraph()->GetSchema()->TrySetDefaultObject(*Pin, Object);
        }
        else if (Kind == TEXT("break")) { Pin->BreakAllPinLinks(true); }
        else if (Kind == TEXT("link"))
        {
            UEdGraphNode* Other = NodeNamed(BP, Op->GetStringField(TEXT("to_node")), NewNodes);
            UEdGraphPin* OtherPin = Other ? Other->FindPin(FName(*Op->GetStringField(TEXT("to_pin")))) : nullptr;
            if (!OtherPin || Node->GetGraph() != Other->GetGraph() || !Node->GetGraph()->GetSchema()->TryCreateConnection(Pin, OtherPin))
            { return GraphCommandError(TEXT("Cannot connect graph pins")); }
        }
        else { return GraphCommandError(TEXT("Unknown edit operation")); }
    }
    FBlueprintEditorUtils::MarkBlueprintAsModified(BP);
    auto R = MakeShared<FJsonObject>();
    R->SetObjectField(TEXT("nodes"), NodeIds);
    R->SetNumberField(TEXT("operation_count"), Operations->Num());
    return R;
}
