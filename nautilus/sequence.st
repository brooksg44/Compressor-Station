PROGRAM Sequence
(* Station sequence, lead/lag auto sequencing, and the two units' start/stop sequences.
   Gas_Pipeline_Control_Processes.md sections 2.2 and 2.6.

   Station states (StationState):
     0 DOWN          SV-101 and DV-102 closed, gas flows through the bypass BV-103
     1 PRESSURIZING  SV-101 opens and fills the yard from the upstream line
     2 READY         the yard is pressurized: units may start. DV-102 opens once the discharge header is equalized
     3 ONLINE        a unit is loaded: the bypass closes and the station compresses
     4 STOPPING      the units stop; then SV-101 and DV-102 close (the yard stays pressurized)
     9 ESD           protection.ld latched an ESD: everything closes and the yard blows down. RESET returns to DOWN

   Lead/lag (SS_AutoSequence in AUTO; SS_LeadUnit2 picks the lead):
     - READY with no unit running: start the lead (or the lag, if the lead is shut down)
     - lead at full load (StationLoad >= LagStartLoadSP) and discharge still LagStartBelowSP under setpoint
       for 20 s: start the lag
     - both loaded and StationLoad below LagStopLoadSP for 30 s (both recycling): stop the lag
   In MAN the unit START and STOP buttons are the only way to start or stop a unit.

   Everything here is a request (..Req). protection.ld turns requests into commands, or refuses them. *)
VAR
    u1, u2 : UnitSequencer;
    stationStartPB : R_TRIG;
    pressTmr : TON;
    lagStartTmr, lagStopTmr : TON;
    leadIs2, autoMode, stationStop, noneRunning : BOOL;
    leadAvail, lagAvail, leadLoaded, lagIdle, bothLoaded : BOOL;
    startLead, startLag, stopLag : BOOL;
    u1Done, u2Done : BOOL;
END_VAR
VAR CONSTANT
    DOWN : INT := 0;
    PRESSURIZING : INT := 1;
    READY : INT := 2;
    ONLINE : INT := 3;
    STOPPING : INT := 4;
    ESD : INT := 9;
END_VAR

(* ---- the station ---- *)
stationStartPB(CLK := PB_StationStart);
stationStop := NOT PB_StationStop_NC;
pressTmr(IN := StationState = PRESSURIZING, PT := T#60S);
u1Done := (U1_Step = 0) OR (U1_Step = 20);
u2Done := (U2_Step = 0) OR (U2_Step = 20);

IF StationESD THEN
    StationState := ESD;
ELSE
    CASE StationState OF
        DOWN:
            IF stationStartPB.Q AND NOT stationStop THEN
                StationState := PRESSURIZING;
                StationStartFail := FALSE;
            END_IF;
        PRESSURIZING:
            IF ZSO101_SV AND (ABS(PT101_Suction - PT100_Upstream) < PressurizedDP) THEN
                StationState := READY;
            ELSIF pressTmr.Q THEN
                StationState := DOWN;
                StationStartFail := TRUE;
            END_IF;
        READY:
            IF U1_Loaded OR U2_Loaded THEN StationState := ONLINE; END_IF;
        ONLINE:
            IF NOT (U1_Loaded OR U2_Loaded) THEN StationState := READY; END_IF;
        STOPPING:
            IF u1Done AND u2Done THEN StationState := DOWN; END_IF;
        ESD:
            StationState := DOWN;   (* the ESD was reset *)
    ELSE
        StationState := DOWN;
    END_CASE;
    IF stationStop AND (StationState >= PRESSURIZING) AND (StationState <= ONLINE) THEN
        StationState := STOPPING;
    END_IF;
END_IF;

StationReady := (StationState = READY) OR (StationState = ONLINE);
StationOnline := StationState = ONLINE;
SV101_Req := (StationState >= PRESSURIZING) AND (StationState <= STOPPING);
DV102_Req := (StationState >= READY) AND (StationState <= STOPPING);
BV103_CloseReq := StationState = ONLINE;
BDV104_CloseReq := StationState <> ESD;

(* ---- lead/lag ---- *)
leadIs2 := SS_LeadUnit2;
autoMode := SS_AutoSequence;
IF leadIs2 THEN
    leadAvail := U2_Available; lagAvail := U1_Available;
    leadLoaded := U2_Loaded; lagIdle := U1_Available;
ELSE
    leadAvail := U1_Available; lagAvail := U2_Available;
    leadLoaded := U1_Loaded; lagIdle := U2_Available;
END_IF;
noneRunning := u1Done AND u2Done;
bothLoaded := U1_Loaded AND U2_Loaded;
lagStartTmr(IN := autoMode AND StationOnline AND leadLoaded AND lagIdle AND (StationLoad >= LagStartLoadSP)
                  AND (PT102_Discharge < DischargeSP - LagStartBelowSP), PT := T#20S);
lagStopTmr(IN := autoMode AND bothLoaded AND (StationLoad <= LagStopLoadSP), PT := T#30S);
startLead := autoMode AND StationReady AND noneRunning AND leadAvail;
startLag := autoMode AND StationReady AND ((noneRunning AND NOT leadAvail AND lagAvail) OR lagStartTmr.Q);
stopLag := lagStopTmr.Q;

(* ---- unit commands: the panel buttons, lead/lag, and the station stopping ---- *)
U1_StartReq := U1_PB_Start OR (startLead AND NOT leadIs2) OR (startLag AND leadIs2);
U2_StartReq := U2_PB_Start OR (startLead AND leadIs2) OR (startLag AND NOT leadIs2);
U1_StopReq := NOT U1_PB_Stop_NC OR (StationState = STOPPING) OR (StationState = DOWN) OR (stopLag AND leadIs2);
U2_StopReq := NOT U2_PB_Stop_NC OR (StationState = STOPPING) OR (StationState = DOWN) OR (stopLag AND NOT leadIs2);

u1(Start := U1_StartReq, Stop := U1_StopReq, Trip := U1_Trip, StationReady := StationReady, StationDVOpen := ZSO102_DV,
   LubeOil := U1_PT_LubeOil, Speed := U1_SE_Speed, UnitSuction := U1_PT_Suction, HeaderSuction := PT101_Suction,
   IdleSpeed := IdleSpeedSP, Flame := U1_BE_Flame, USVOpen := U1_ZSO_USV, UDVOpen := U1_ZSO_UDV, VentClosed := U1_ZSC_Vent,
   Step => U1_Step, LubeReq => U1_LubeReq, USVReq => U1_USVReq, UDVReq => U1_UDVReq, VentCloseReq => U1_VentCloseReq,
   StarterReq => U1_StarterReq, FuelReq => U1_FuelReq, IgnitorReq => U1_IgnitorReq, SeqSpeed => U1_SeqSpeed,
   Loaded => U1_Loaded, Fired => U1_Fired, Running => U1_Running, Available => U1_Available, ASCForce => U1_ASC_Force,
   FailToLight => U1_FailToLight, SeqFault => U1_SeqFault);

u2(Start := U2_StartReq, Stop := U2_StopReq, Trip := U2_Trip, StationReady := StationReady, StationDVOpen := ZSO102_DV,
   LubeOil := U2_PT_LubeOil, Speed := U2_SE_Speed, UnitSuction := U2_PT_Suction, HeaderSuction := PT101_Suction,
   IdleSpeed := IdleSpeedSP, Flame := U2_BE_Flame, USVOpen := U2_ZSO_USV, UDVOpen := U2_ZSO_UDV, VentClosed := U2_ZSC_Vent,
   Step => U2_Step, LubeReq => U2_LubeReq, USVReq => U2_USVReq, UDVReq => U2_UDVReq, VentCloseReq => U2_VentCloseReq,
   StarterReq => U2_StarterReq, FuelReq => U2_FuelReq, IgnitorReq => U2_IgnitorReq, SeqSpeed => U2_SeqSpeed,
   Loaded => U2_Loaded, Fired => U2_Fired, Running => U2_Running, Available => U2_Available, ASCForce => U2_ASC_Force,
   FailToLight => U2_FailToLight, SeqFault => U2_SeqFault);
END_PROGRAM
