class WAR_LiveCheatManager extends WAR_CheatManager within BioPlayerController;

var transient WAR_LiveRouteState LiveSwitch;

public exec function AWARLiveOn()
{
    local BioWeaponRanged Weapon;

    if (LiveSwitch == None)
    {
        LiveSwitch = new (Self, "WAR_LiveSwitch") Class'WAR_LiveRouteState';
    }
    LiveSwitch.bEnabled = TRUE;
    foreach Outer.AllActors(Class'BioWeaponRanged', Weapon)
    {
        Class'WAR_LiveRouteState'.static.ReconcileWeapon(Weapon);
    }
    LogInternal("AWAR3|stage=enabled|audio_changed=FALSE");
}

public exec function AWARLiveOff()
{
    local BioWeaponRanged Weapon;

    if (LiveSwitch != None)
    {
        LiveSwitch.bEnabled = FALSE;
    }
    foreach Outer.AllActors(Class'BioWeaponRanged', Weapon)
    {
        Class'WAR_LiveRouteState'.static.ReconcileWeapon(Weapon);
    }
    LogInternal("AWAR3|stage=disabled|audio_changed=FALSE");
}

public exec function AWARLiveStatus()
{
    local BioWeaponRanged Weapon;

    foreach Outer.AllActors(Class'BioWeaponRanged', Weapon)
    {
        Class'WAR_LiveRouteState'.static.ReportWeapon(Weapon, "status");
    }
}
