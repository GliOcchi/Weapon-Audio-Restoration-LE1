public exec function AWARCheck()
{
    local Bio2DA Routes;
    local BioAppearanceItemWeapon Original;
    local BioAppearanceItemWeapon Avenger;
    local BioAppearanceItemWeapon Mattock;
    local BioItemWeaponRanged First;
    local BioItemWeaponRanged Second;
    local BioGameEffectSetProperty Setter;
    local bool Valid;
    local int I;
    local int J;

    Routes = Bio2DA(DynamicLoadObject("WAR_AudioRouting.WAR_ModelAppearanceRoutes", Class'Bio2DA', TRUE));
    Original = BioAppearanceItemWeapon(DynamicLoadObject("BIOG_WPN_ALL_MASTER_L.Appearance.Assault_Rifle.Default_WPN_ASL_Appr", Class'BioAppearanceItemWeapon', TRUE));
    Avenger = BioAppearanceItemWeapon(DynamicLoadObject("WAR_AudioRouting.WAR_Avenger_Appearance", Class'BioAppearanceItemWeapon', TRUE));
    Mattock = BioAppearanceItemWeapon(DynamicLoadObject("WAR_AudioRouting.WAR_Mattock_Appearance", Class'BioAppearanceItemWeapon', TRUE));
    if (Routes == None || Original == None || Avenger == None || Mattock == None)
    {
        LogInternal("AWAR2|result=FAIL|stage=asset_load");
        return;
    }
    AWARInspectAppearance(Original, "original");
    AWARInspectAppearance(Avenger, "avenger");
    AWARInspectAppearance(Mattock, "mattock");
    if (Original.m_variants.Length != 16 || Original.m_vfxSpecs.Length != 11 || Avenger.m_variants.Length != 16 || Mattock.m_variants.Length != 16 || Avenger.m_vfxSpecs.Length != 11 || Mattock.m_vfxSpecs.Length != 11)
    {
        LogInternal("AWAR2|result=FAIL|stage=full_baseline|variants=" $ Original.m_variants.Length $ "|specs=" $ Original.m_vfxSpecs.Length);
        return;
    }

    // Scratch UObjects only: never added to an inventory or attached to an actor.
    First = new (Self) Class'BioItemWeaponRanged';
    Second = new (Self) Class'BioItemWeaponRanged';
    Setter = new (Self) Class'BioGameEffectSetProperty';
    First.m_oAppearance = Original;
    Second.m_oAppearance = Original;
    Setter.m_p2DA = Routes;
    Setter.m_nmProperty = 'm_oAppearance';
    Setter.m_nmColumn = 'Appearance';
    Setter.m_bZeroOnUnapply = FALSE;
    Setter.m_nID = 326;
    Setter.Apply(First);
    Setter.m_nID = 324;
    Setter.Apply(Second);
    Valid = First.m_oAppearance == Avenger && Second.m_oAppearance == Mattock && Avenger != Mattock;
    LogInternal("AWAR2|stage=assigned|avenger=" $ First.m_oAppearance $ "|mattock=" $ Second.m_oAppearance $ "|valid=" $ Valid);

    Valid = Valid && Avenger.m_variants.Length == Original.m_variants.Length && Mattock.m_variants.Length == Original.m_variants.Length;
    Valid = Valid && Avenger.m_vfxSpecs.Length == Original.m_vfxSpecs.Length && Mattock.m_vfxSpecs.Length == Original.m_vfxSpecs.Length;
    if (Valid)
    {
        for (I = 0; I < Original.m_variants.Length; ++I)
        {
            Valid = Valid && Avenger.m_variants[I].m_oModelMesh == Original.m_variants[I].m_oModelMesh;
            Valid = Valid && Mattock.m_variants[I].m_oModelMesh == Original.m_variants[I].m_oModelMesh;
            Valid = Valid && Avenger.m_variants[I].m_Label == Original.m_variants[I].m_Label && Mattock.m_variants[I].m_Label == Original.m_variants[I].m_Label;
            Valid = Valid && Avenger.m_variants[I].m_oWeaponAnimSet == Original.m_variants[I].m_oWeaponAnimSet && Mattock.m_variants[I].m_oWeaponAnimSet == Original.m_variants[I].m_oWeaponAnimSet;
            Valid = Valid && Avenger.m_variants[I].m_oWeaponAnimTree == Original.m_variants[I].m_oWeaponAnimTree && Mattock.m_variants[I].m_oWeaponAnimTree == Original.m_variants[I].m_oWeaponAnimTree;
            Valid = Valid && Avenger.m_variants[I].m_oPhysicsAsset == Original.m_variants[I].m_oPhysicsAsset && Mattock.m_variants[I].m_oPhysicsAsset == Original.m_variants[I].m_oPhysicsAsset;
            Valid = Valid && Avenger.m_variants[I].m_aMaterials.Length == Original.m_variants[I].m_aMaterials.Length && Mattock.m_variants[I].m_aMaterials.Length == Original.m_variants[I].m_aMaterials.Length;
            if (Valid)
            {
                for (J = 0; J < Original.m_variants[I].m_aMaterials.Length; ++J)
                {
                    Valid = Valid && Avenger.m_variants[I].m_aMaterials[J] == Original.m_variants[I].m_aMaterials[J] && Mattock.m_variants[I].m_aMaterials[J] == Original.m_variants[I].m_aMaterials[J];
                }
            }
        }
        for (I = 0; I < Original.m_vfxSpecs.Length; ++I)
        {
            Valid = Valid && Avenger.m_vfxSpecs[I].m_type == Original.m_vfxSpecs[I].m_type;
            Valid = Valid && Mattock.m_vfxSpecs[I].m_type == Original.m_vfxSpecs[I].m_type;
            Valid = Valid && Avenger.m_vfxSpecs[I].m_appearance != Original.m_vfxSpecs[I].m_appearance;
            Valid = Valid && Mattock.m_vfxSpecs[I].m_appearance != Original.m_vfxSpecs[I].m_appearance;
            Valid = Valid && Avenger.m_vfxSpecs[I].m_appearance != Mattock.m_vfxSpecs[I].m_appearance;
            Valid = Valid && Avenger.m_vfxSpecs[I].m_appearance.vfxMuzzleFlash != Mattock.m_vfxSpecs[I].m_appearance.vfxMuzzleFlash;
            Valid = Valid && Avenger.m_vfxSpecs[I].m_appearance.vfxMuzzleFlash.oSoundCue == Original.m_vfxSpecs[I].m_appearance.vfxMuzzleFlash.oSoundCue;
            Valid = Valid && Mattock.m_vfxSpecs[I].m_appearance.vfxMuzzleFlash.oSoundCue == Original.m_vfxSpecs[I].m_appearance.vfxMuzzleFlash.oSoundCue;
        }
    }
    LogInternal("AWAR2|stage=branches|valid=" $ Valid);

    // Unapply does not restore the original object. Restore both scratch fields explicitly.
    First.m_oAppearance = Original;
    Second.m_oAppearance = Original;
    Valid = Valid && First.m_oAppearance == Original && Second.m_oAppearance == Original;
    if (Valid)
    {
        LogInternal("AWAR2|result=PASS|restored=TRUE|inventory_changed=FALSE|audio_changed=FALSE");
    }
    else
    {
        LogInternal("AWAR2|result=FAIL|stage=validation|inventory_changed=FALSE|audio_changed=FALSE");
    }
}

private function AWARInspectAppearance(BioAppearanceItemWeapon Appearance, string Kind)
{
    local int I;
    local int J;

    LogInternal("AWAR2|stage=appearance|kind=" $ Kind $ "|object=" $ Appearance $ "|variants=" $ Appearance.m_variants.Length $ "|specs=" $ Appearance.m_vfxSpecs.Length);
    // Bounded read-only logging also runs on a rejected baseline, before scratch allocation.
    for (I = 0; I < Appearance.m_variants.Length && I < 64; ++I)
    {
        LogInternal("AWAR2|stage=variant|kind=" $ Kind $ "|index=" $ I $ "|label=" $ Appearance.m_variants[I].m_Label $ "|mesh=" $ Appearance.m_variants[I].m_oModelMesh $ "|anim=" $ Appearance.m_variants[I].m_oWeaponAnimSet $ "|tree=" $ Appearance.m_variants[I].m_oWeaponAnimTree $ "|physics=" $ Appearance.m_variants[I].m_oPhysicsAsset $ "|materials=" $ Appearance.m_variants[I].m_aMaterials.Length);
        for (J = 0; J < Appearance.m_variants[I].m_aMaterials.Length && J < 16; ++J)
        {
            LogInternal("AWAR2|stage=material|kind=" $ Kind $ "|variant=" $ I $ "|index=" $ J $ "|object=" $ Appearance.m_variants[I].m_aMaterials[J]);
        }
    }
}
