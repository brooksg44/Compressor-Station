PROGRAM Panel
(* The control panel's readouts, its stack light, and the discharge setpoint buttons. An OIP display or lamp
   can only show a PLC output, so every value on the panel is copied out here. *)
VAR
    spUp, spDown : R_TRIG;
END_VAR
VAR CONSTANT
    SP_STEP : REAL := 10.0;    (* psi per press *)
    SP_MIN : REAL := 700.0;    (* psig *)
    SP_MAX : REAL := 940.0;    (* psig, kept below the PSH-102 shutdown *)
    GREEN : INT := 1;
    AMBER : INT := 2;
    RED : INT := 4;
END_VAR

(* SP +10 / SP -10 move the discharge setpoint, the same tag gas control writes from the dashboard *)
spUp(CLK := PB_SetpointUp);
spDown(CLK := PB_SetpointDown);
IF spUp.Q THEN DischargeSP := MIN(DischargeSP + SP_STEP, SP_MAX); END_IF;
IF spDown.Q THEN DischargeSP := MAX(DischargeSP - SP_STEP, SP_MIN); END_IF;

D_Suction := REAL_TO_INT(PT101_Suction);
D_Discharge := REAL_TO_INT(PT102_Discharge);
D_Mainline := REAL_TO_INT(PT103_Mainline);
D_Flow := REAL_TO_INT(FT104_Station);
D_DischTemp := REAL_TO_INT(TT105_Discharge);
D_Setpoint := REAL_TO_INT(DischargeSP);
D_Scrubber := REAL_TO_INT(LT110_Scrubber);
D_StationState := StationState;

U1_D_Speed := REAL_TO_INT(U1_SE_Speed);
U1_D_ASV := REAL_TO_INT(U1_ZT_ASV);
U1_D_Margin := REAL_TO_INT(U1_SurgeMargin);
U1_D_Step := U1_Step;
U1_D_FirstOut := U1_FirstOut;
U2_D_Speed := REAL_TO_INT(U2_SE_Speed);
U2_D_ASV := REAL_TO_INT(U2_ZT_ASV);
U2_D_Margin := REAL_TO_INT(U2_SurgeMargin);
U2_D_Step := U2_Step;
U2_D_FirstOut := U2_FirstOut;

(* stack light: green online, amber any alarm, red ESD or a unit shut down *)
StackLight := 0;
IF StationOnline THEN StackLight := StackLight + GREEN; END_IF;
IF AnyAlarm THEN StackLight := StackLight + AMBER; END_IF;
IF AnyShutdown THEN StackLight := StackLight + RED; END_IF;
END_PROGRAM
