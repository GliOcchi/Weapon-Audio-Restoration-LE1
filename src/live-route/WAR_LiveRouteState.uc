class WAR_LiveRouteState extends Object transient;

var transient BioItemWeaponRanged RoutedItem;
var transient BioAppearanceItemWeapon Original;
var transient BioAppearanceItemWeapon Routed;
var transient BioPawn RoutedPawn;
var transient bool bEnabled;

public static function bool IsEnabled(Pawn OwnerPawn)
{
    local BioPlayerController PC;
    local WAR_LiveRouteState ModeState;

    if (OwnerPawn == None || !OwnerPawn.IsHumanControlled())
    {
        return FALSE;
    }
    PC = BioPlayerController(OwnerPawn.Controller);
    if (PC == None || PC.Pawn != OwnerPawn || PC.CheatManager == None)
    {
        return FALSE;
    }
    ModeState = WAR_LiveRouteState(FindObject(PathName(PC.CheatManager) $ ".WAR_LiveSwitch", Class'WAR_LiveRouteState'));
    return ModeState != None && ModeState.bEnabled;
}

public static function bool RestoreItem(BioItemWeaponRanged Item)
{
    local WAR_LiveRouteState State;
    local BioEquipment Equipment;
    local int Slot;

    if (Item == None || Item.m_oAppearance == None)
    {
        return FALSE;
    }
    State = WAR_LiveRouteState(Item.m_oAppearance.Outer);
    if (State == None || State.RoutedItem != Item || State.Routed != Item.m_oAppearance || State.Original == None)
    {
        if (State != None)
        {
            LogInternal("AWAR3|result=FAIL|stage=unknown_state|item=" $ Item);
        }
        return FALSE;
    }
    Item.m_oAppearance = State.Original;
    if (State.RoutedPawn != None && State.RoutedPawn.m_oBehavior != None)
    {
        Equipment = State.RoutedPawn.m_oBehavior.m_oEquipment;
        if (Equipment != None)
        {
            for (Slot = 0; Slot < 4; ++Slot)
            {
                if (Equipment.m_QuickSlotArray[Slot] != None && Equipment.m_QuickSlotArray[Slot].m_oItem == Item)
                {
                    BioWeaponRanged(Equipment.m_QuickSlotArray[Slot]).ReleaseVisualEffect(1);
                }
            }
        }
    }
    LogInternal("AWAR3|stage=restore|item=" $ Item $ "|appearance=" $ Item.m_oAppearance $ "|valid=" $ (Item.m_oAppearance == State.Original));
    State.RoutedItem = None;
    State.RoutedPawn = None;
    State.Routed = None;
    State.Original = None;
    return TRUE;
}

public static function bool RouteItem(BioItemWeaponRanged Item, Pawn OwnerPawn)
{
    local BioAppearanceItemWeapon Source;
    local BioAppearanceItemWeapon Template;
    local WAR_LiveRouteState State;
    local int ExpectedVariant;

    if (Item == None)
    {
        return FALSE;
    }
    if (!IsEnabled(OwnerPawn))
    {
        return RestoreItem(Item);
    }
    if (Item.m_eWeaponRangedType != EBioItemWeaponRangedType.ITEM_WEAPON_RANGED_ASSAULT_RIFLE)
    {
        return FALSE;
    }
    if (Item.m_oAppearance == None)
    {
        return FALSE;
    }
    State = WAR_LiveRouteState(Item.m_oAppearance.Outer);
    if (State != None)
    {
        if (State.RoutedItem == Item && State.RoutedPawn == OwnerPawn && State.Routed == Item.m_oAppearance)
        {
            return FALSE;
        }
        RestoreItem(Item);
    }
    Source = BioAppearanceItemWeapon(Item.m_oAppearance);
    if (Source == None || Source != DynamicLoadObject("BIOG_WPN_ALL_MASTER_L.Appearance.Assault_Rifle.Default_WPN_ASL_Appr", Class'BioAppearanceItemWeapon', TRUE))
    {
        return FALSE;
    }
    if (Item.m_manufacturer == 326)
    {
        Template = BioAppearanceItemWeapon(DynamicLoadObject("WAR_AudioRouting.WAR_Avenger_Appearance", Class'BioAppearanceItemWeapon', TRUE));
        ExpectedVariant = 0;
    }
    else if (Item.m_manufacturer == 324)
    {
        Template = BioAppearanceItemWeapon(DynamicLoadObject("WAR_AudioRouting.WAR_Mattock_Appearance", Class'BioAppearanceItemWeapon', TRUE));
        ExpectedVariant = 1;
    }
    if (Template == None || Source.m_variants.Length != 16 || Template.m_variants.Length != 16 || Source.m_vfxSpecs.Length != 11 || Template.m_vfxSpecs.Length != 11)
    {
        return FALSE;
    }
    if (Item.GetSkeletalMesh() != Template.m_variants[ExpectedVariant].m_oModelMesh)
    {
        LogInternal("AWAR3|stage=skip_model|item=" $ Item $ "|manufacturer=" $ Item.m_manufacturer $ "|mesh=" $ Item.GetSkeletalMesh());
        return FALSE;
    }
    State = new (Item) Class'WAR_LiveRouteState';
    State.RoutedItem = Item;
    State.RoutedPawn = BioPawn(OwnerPawn);
    State.Original = Source;
    // The native duplicator retains const/inherited fields as well as complete variants.
    State.Routed = BioAppearanceItemWeapon(Item.BioDuplicate(Template, State));
    if (State.Routed == None || State.Routed == Template || State.Routed.Outer != State || !ValidateDuplicate(Template, State.Routed))
    {
        LogInternal("AWAR3|result=FAIL|stage=duplicate|item=" $ Item);
        return FALSE;
    }
    Item.m_oAppearance = State.Routed;
    LogInternal("AWAR3|stage=route|item=" $ Item $ "|manufacturer=" $ Item.m_manufacturer $ "|pawn=" $ OwnerPawn $ "|appearance=" $ Item.m_oAppearance $ "|mesh=" $ Item.GetSkeletalMesh() $ "|audio_changed=FALSE");
    return TRUE;
}

private static function bool ValidateDuplicate(BioAppearanceItemWeapon Template, BioAppearanceItemWeapon Copy)
{
    local int I;
    local int J;

    if (Copy.m_variants.Length != Template.m_variants.Length || Copy.m_vfxSpecs.Length != Template.m_vfxSpecs.Length || Copy.m_oPawnWeaponAnimations != Template.m_oPawnWeaponAnimations || Copy.m_pDeathVFXControl != Template.m_pDeathVFXControl || Copy.m_pDeathVFX != Template.m_pDeathVFX || Copy.m_oShieldView != Template.m_oShieldView || Copy.m_nmPhysicsImpactBone != Template.m_nmPhysicsImpactBone || Copy.m_fVFXScale != Template.m_fVFXScale || Copy.m_fNotifyRBCollisionThreshold != Template.m_fNotifyRBCollisionThreshold || Copy.m_bNotifyRBCollision != Template.m_bNotifyRBCollision || Copy.m_bIsTargetZoneEnabled != Template.m_bIsTargetZoneEnabled || Copy.m_aTargetZone.Length != Template.m_aTargetZone.Length)
    {
        return FALSE;
    }
    for (I = 0; I < Template.m_aTargetZone.Length; ++I)
    {
        if (Copy.m_aTargetZone[I] != Template.m_aTargetZone[I])
        {
            return FALSE;
        }
    }
    for (I = 0; I < Template.m_variants.Length; ++I)
    {
        if (Copy.m_variants[I].m_Label != Template.m_variants[I].m_Label || Copy.m_variants[I].m_oModelMesh != Template.m_variants[I].m_oModelMesh || Copy.m_variants[I].m_oWeaponAnimSet != Template.m_variants[I].m_oWeaponAnimSet || Copy.m_variants[I].m_oWeaponAnimTree != Template.m_variants[I].m_oWeaponAnimTree || Copy.m_variants[I].m_oPhysicsAsset != Template.m_variants[I].m_oPhysicsAsset || Copy.m_variants[I].m_aMaterials.Length != Template.m_variants[I].m_aMaterials.Length)
        {
            return FALSE;
        }
        for (J = 0; J < Template.m_variants[I].m_aMaterials.Length; ++J)
        {
            if (Copy.m_variants[I].m_aMaterials[J] != Template.m_variants[I].m_aMaterials[J])
            {
                return FALSE;
            }
        }
    }
    for (I = 0; I < Template.m_vfxSpecs.Length; ++I)
    {
        if (Copy.m_vfxSpecs[I].m_type != Template.m_vfxSpecs[I].m_type || Copy.m_vfxSpecs[I].m_appearance != Template.m_vfxSpecs[I].m_appearance)
        {
            return FALSE;
        }
    }
    return TRUE;
}

public static function ReconcileWeapon(BioWeaponRanged Weapon)
{
    if (Weapon == None)
    {
        return;
    }
    if (RouteItem(BioItemWeaponRanged(Weapon.m_oItem), Weapon.Instigator))
    {
        // Only the primary muzzle template differs. Invalidate its old runtime effect once.
        Weapon.ReleaseVisualEffect(1);
    }
}

public static function ReportWeapon(BioWeaponRanged Weapon, string Stage)
{
    local WAR_LiveRouteState State;
    local BioAppearanceItemWeapon Appearance;
    local BioAppearanceItemWeapon Avenger;
    local BioAppearanceItemWeapon Mattock;
    local bool SelectedPrivate;
    local bool SelectedCurrent;
    local int I;

    if (Weapon == None || Weapon.m_oItem == None || Weapon.m_oItem.m_oAppearance == None)
    {
        return;
    }
    State = WAR_LiveRouteState(Weapon.m_oItem.m_oAppearance.Outer);
    if (State == None && !IsEnabled(Weapon.Instigator) && Stage != "status")
    {
        return;
    }
    Appearance = BioAppearanceItemWeapon(Weapon.m_oItem.m_oAppearance);
    if (Appearance != None)
    {
        for (I = 0; I < Appearance.m_vfxSpecs.Length; ++I)
        {
            SelectedCurrent = SelectedCurrent || Weapon.m_pCachedVFXAppearance == Appearance.m_vfxSpecs[I].m_appearance;
        }
    }
    // Classify the actual native cache independently of the item's restored state.
    Avenger = BioAppearanceItemWeapon(DynamicLoadObject("WAR_AudioRouting.WAR_Avenger_Appearance", Class'BioAppearanceItemWeapon', TRUE));
    Mattock = BioAppearanceItemWeapon(DynamicLoadObject("WAR_AudioRouting.WAR_Mattock_Appearance", Class'BioAppearanceItemWeapon', TRUE));
    if (Avenger != None && Mattock != None && Weapon.m_pCachedVFXAppearance != None)
    {
        for (I = 0; I < Avenger.m_vfxSpecs.Length; ++I)
        {
            SelectedPrivate = SelectedPrivate || Weapon.m_pCachedVFXAppearance == Avenger.m_vfxSpecs[I].m_appearance;
        }
        for (I = 0; I < Mattock.m_vfxSpecs.Length; ++I)
        {
            SelectedPrivate = SelectedPrivate || Weapon.m_pCachedVFXAppearance == Mattock.m_vfxSpecs[I].m_appearance;
        }
    }
    LogInternal("AWAR3|stage=" $ Stage $ "|weapon=" $ Weapon $ "|item=" $ Weapon.m_oItem $ "|manufacturer=" $ Weapon.m_oItem.m_manufacturer $ "|pawn=" $ Weapon.Instigator $ "|routed=" $ (State != None) $ "|cached=" $ Weapon.m_pCachedVFXAppearance $ "|selected_private=" $ SelectedPrivate $ "|selected_current=" $ SelectedCurrent $ "|shots=" $ Weapon.ShotCount $ "|heat=" $ Weapon.m_fCurrentHeat);
    if (Weapon.m_visualEffects[1] != None)
    {
        LogInternal("AWAR3|stage=muzzle|weapon=" $ Weapon $ "|effect=" $ Weapon.m_visualEffects[1] $ "|cue=" $ Weapon.m_visualEffects[1].oSoundCue);
        if (Weapon.m_pCachedVFXAppearance != None && Weapon.m_pCachedVFXAppearance.vfxMuzzleFlash != None)
        {
            LogInternal("AWAR3|stage=muzzle_match|weapon=" $ Weapon $ "|cue_matches_selected=" $ (Weapon.m_visualEffects[1].oSoundCue == Weapon.m_pCachedVFXAppearance.vfxMuzzleFlash.oSoundCue));
        }
    }
}
