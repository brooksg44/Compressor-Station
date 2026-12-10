(* Gas turbine / centrifugal compressor unit protection: shutdowns, first-out, alarms, and the permissives that
   turn the sequence's requests into output commands. One instance per unit, in protection.ld.
   Gas_Pipeline_Control_Processes.md section 2.3.

   A shutdown latches (Trip) and holds the unit locked out until RESET, and only once every cause has cleared.
   The first cause to arrive records its code in FirstOut, so the operator knows which one tripped the unit
   and not just everything that followed it:
     1 station ESD           2 high vibration       3 low lube oil        4 high exhaust temperature (T5)
     5 overspeed             6 flame failure        7 scrubber high-high  8 high discharge pressure (PSH)
     9 high discharge temp   10 start sequence failure
   On a shutdown, fuel closes at once, the unit valves close and the case vent opens (blowdown). Lube oil stays
   on: it protects the bearings while the shaft runs down. *)
FUNCTION_BLOCK UnitProtection
VAR_INPUT
    StationESD : BOOL;
    ScrubberHH : BOOL;
    DischargeHigh : BOOL;
    DischTempHigh : BOOL;
    Reset : BOOL;
    Fired : BOOL;           (* a flame is expected *)
    Flame : BOOL;
    FailToLight : BOOL;
    SeqFault : BOOL;
    SurgeAlarm : BOOL;
    Speed : REAL;
    Vibration : REAL;
    LubeOil : REAL;
    T5 : REAL;
    VibAlarmSP, VibTripSP, T5AlarmSP, T5TripSP, LubeAlarmSP, LubeTripSP, OverspeedSP : REAL;
    LubeReq, USVReq, UDVReq, VentCloseReq, StarterReq, FuelReq, IgnitorReq : BOOL;
END_VAR
VAR_OUTPUT
    Trip : BOOL;
    Alarm : BOOL;
    FirstOut : INT;
    LubeCmd, USVCmd, UDVCmd, VentCloseCmd, StarterCmd, FuelCmd, IgnitorCmd : BOOL;
END_VAR
VAR
    Turning, LubeAlm : BOOL;
    TripVib, TripLube, TripT5, TripOverspeed, TripFlame : BOOL;
    UnitCause, StationCause : BOOL;
END_VAR
VAR CONSTANT
    TURNING_SPEED : REAL := 10.0;
    FO_NONE : INT := 0;
    FO_ESD : INT := 1;
    FO_VIB : INT := 2;
    FO_LUBE : INT := 3;
    FO_T5 : INT := 4;
    FO_OVERSPEED : INT := 5;
    FO_FLAME : INT := 6;
    FO_SCRUBBER : INT := 7;
    FO_PSH : INT := 8;
    FO_TSH : INT := 9;
    FO_START : INT := 10;
END_VAR
LD
  RUNG turning (* above 10 % the bearings need oil, so low lube oil pressure counts *)
    GE(Speed, TURNING_SPEED) ( Turning )

  // ---- the unit's own shutdowns ----
  RUNG vib (* VSHH: shaft vibration over the trip setting for 1 s *)
    GE(Vibration, VibTripSP) tv:TON(PT := T#1S) ( TripVib )

  RUNG lube (* PSLL: lube oil pressure low for 3 s while the shaft turns *)
    Turning LT(LubeOil, LubeTripSP) tl:TON(PT := T#3S) ( TripLube )

  RUNG t5 (* TSHH: exhaust temperature over the trip setting for 2 s *)
    GE(T5, T5TripSP) tt:TON(PT := T#2S) ( TripT5 )

  RUNG overspeed (* SSHH: no delay; an overspeed runs away in seconds *)
    GE(Speed, OverspeedSP) ( TripOverspeed )

  RUNG flame (* BSL: fuel is on but the flame detector sees nothing for 1 s, so unburnt gas is flowing *)
    Fired /Flame tf:TON(PT := T#1S) ( TripFlame )

  RUNG unit_cause (* any shutdown the unit raised itself *)
    [ TripVib | TripLube | TripT5 | TripOverspeed | TripFlame | FailToLight | SeqFault ] ( UnitCause )

  RUNG station_cause (* any shutdown the station imposes on every unit *)
    [ StationESD | ScrubberHH | DischargeHigh | DischTempHigh ] ( StationCause )

  // ---- first-out: a cause writes its code only while FirstOut is still empty ----
  RUNG fo_esd (* station ESD *)
    StationESD EQ(FirstOut, FO_NONE) { FirstOut := FO_ESD }
  RUNG fo_vib (* high vibration *)
    TripVib EQ(FirstOut, FO_NONE) { FirstOut := FO_VIB }
  RUNG fo_lube (* low lube oil *)
    TripLube EQ(FirstOut, FO_NONE) { FirstOut := FO_LUBE }
  RUNG fo_t5 (* high exhaust temperature *)
    TripT5 EQ(FirstOut, FO_NONE) { FirstOut := FO_T5 }
  RUNG fo_overspeed (* overspeed *)
    TripOverspeed EQ(FirstOut, FO_NONE) { FirstOut := FO_OVERSPEED }
  RUNG fo_flame (* flame failure, or no light-off *)
    [ TripFlame | FailToLight ] EQ(FirstOut, FO_NONE) { FirstOut := FO_FLAME }
  RUNG fo_scrubber (* scrubber high-high: liquid would wreck the compressor *)
    ScrubberHH EQ(FirstOut, FO_NONE) { FirstOut := FO_SCRUBBER }
  RUNG fo_psh (* station discharge pressure high *)
    DischargeHigh EQ(FirstOut, FO_NONE) { FirstOut := FO_PSH }
  RUNG fo_tsh (* station discharge temperature high *)
    DischTempHigh EQ(FirstOut, FO_NONE) { FirstOut := FO_TSH }
  RUNG fo_start (* a start step timed out *)
    SeqFault EQ(FirstOut, FO_NONE) { FirstOut := FO_START }

  // ---- the lockout ----
  RUNG trip_set (* any cause latches the shutdown *)
    [ UnitCause | StationCause ] ( S Trip )

  RUNG trip_reset (* RESET releases it, but only once every cause has cleared *)
    +Reset /UnitCause /StationCause ( R Trip )

  RUNG fo_clear (* the same RESET empties the first-out for the next event *)
    +Reset /UnitCause /StationCause { FirstOut := FO_NONE }

  // ---- alarms ----
  RUNG lube_alarm (* PSL: lube oil pressure low while turning *)
    Turning LT(LubeOil, LubeAlarmSP) ( LubeAlm )

  RUNG alarm (* any pre-shutdown alarm, or running left of the surge line *)
    [ GE(Vibration, VibAlarmSP) | GE(T5, T5AlarmSP) | LubeAlm | SurgeAlarm ] ( Alarm )

  // ---- output permissives: the sequence asks, the protection decides ----
  RUNG cmd_lube (* lube oil is never refused: it protects the bearings through a shutdown too *)
    LubeReq ( LubeCmd )

  RUNG cmd_usv (* the suction valve closes on a shutdown or ESD *)
    USVReq /Trip /StationESD ( USVCmd )

  RUNG cmd_udv (* the discharge valve closes on a shutdown or ESD *)
    UDVReq /Trip /StationESD ( UDVCmd )

  RUNG cmd_vent (* the vent is held closed only while asked; a shutdown opens it and blows the unit down *)
    VentCloseReq /Trip /StationESD ( VentCloseCmd )

  RUNG cmd_starter (* no cranking a shut-down unit *)
    StarterReq /Trip ( StarterCmd )

  RUNG cmd_fuel (* fuel closes on any shutdown or ESD, in the same scan *)
    FuelReq /Trip /StationESD ( FuelCmd )

  RUNG cmd_ignitor (* no spark on a shut-down unit *)
    IgnitorReq /Trip ( IgnitorCmd )
END_LD
END_FUNCTION_BLOCK
