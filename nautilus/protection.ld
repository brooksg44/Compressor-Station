PROGRAM Protection
(* Station ESD, each unit's shutdowns and permissives, valve interlocks, the scrubber dump, the aftercooler fans,
   alarms and panel lamps. Gas_Pipeline_Control_Processes.md sections 2.3, 2.6 and 10.

   Station ESD (49 CFR 192.167): ESD-1 on the panel, ESD-2 at the yard gate, gas detected, fire detected, or
   discharge pressure high-high. It closes SV-101 and DV-102, opens the bypass and BDV-104 (the yard blows
   down), and shuts every unit down. It latches, records its first-out, and RESET releases it only once every
   cause has cleared.

   The ESD outputs are de-energize-to-trip. SV and DV fail closed, BV and BDV fail open, fuel fails closed.
   If this controller stops, or OIP stops hearing from it, the station goes to the ESD state on its own.

   The sequence (sequence.st) only asks (..._Req). The rungs here decide. *)
VAR CONSTANT
    FO_NONE : INT := 0;
    FO_ESD1 : INT := 1;
    FO_ESD2 : INT := 2;
    FO_GAS : INT := 3;
    FO_FIRE : INT := 4;
    FO_PSHH : INT := 5;
    RECYCLE_LAMP : REAL := 5.0;   (* % open *)
END_VAR
LD
  // ================= station ESD =================
  RUNG gas_confirm (* GD-201 must hold 2 s, so one spurious reading doesn't blow the station down *)
    GD201_Gas gasTmr:TON(PT := T#2S) ( GasConfirmed )

  RUNG esd_demand (* every ESD cause present now; the E-stops are normally closed, so a press reads FALSE *)
    [ /ESD1_PB_NC | /ESD2_PB_NC | GasConfirmed | FD202_Fire | GE(PT102_Discharge, DischargeHHSP) ] ( ESDDemand )

  RUNG fo_esd1 (* first-out: ESD-1 on the panel *)
    /ESD1_PB_NC EQ(ESD_FirstOut, FO_NONE) { ESD_FirstOut := FO_ESD1 }
  RUNG fo_esd2 (* first-out: ESD-2 at the gate *)
    /ESD2_PB_NC EQ(ESD_FirstOut, FO_NONE) { ESD_FirstOut := FO_ESD2 }
  RUNG fo_gas (* first-out: combustible gas *)
    GasConfirmed EQ(ESD_FirstOut, FO_NONE) { ESD_FirstOut := FO_GAS }
  RUNG fo_fire (* first-out: fire *)
    FD202_Fire EQ(ESD_FirstOut, FO_NONE) { ESD_FirstOut := FO_FIRE }
  RUNG fo_pshh (* first-out: discharge pressure high-high *)
    GE(PT102_Discharge, DischargeHHSP) EQ(ESD_FirstOut, FO_NONE) { ESD_FirstOut := FO_PSHH }

  RUNG esd_set (* any cause latches the ESD *)
    ESDDemand ( S StationESD )

  RUNG esd_reset (* RESET releases it once every cause has cleared *)
    +PB_Reset /ESDDemand ( R StationESD )

  RUNG esd_fo_clear (* and empties the first-out *)
    +PB_Reset /ESDDemand { ESD_FirstOut := FO_NONE }

  // ================= station valves =================
  RUNG sv_cmd (* SV-101: opens on the sequence's request, closes on ESD *)
    SV101_Req /StationESD ( SV101_OpenCmd )

  RUNG dv_equalized (* the line must not rush back into an empty header: open only once the header is within
                       DVEqualizeSP below the line. A header above the line (blocked in after a stop) just flows out *)
    LT(SUB(PT103_Mainline, PT102_Discharge), DVEqualizeSP) ( DV102_Equalized )

  RUNG dv_cmd (* DV-102: opens once the discharge header is equalized, then holds; closes on ESD *)
    DV102_Req /StationESD [ DV102_Equalized | DV102_OpenCmd ] ( DV102_OpenCmd )

  RUNG bv_cmd (* BV-103: closed only while compressing; open (its fail position) otherwise *)
    BV103_CloseReq /StationESD ( BV103_CloseCmd )

  RUNG bdv_cmd (* BDV-104: held closed except on ESD, when it opens and blows the yard down *)
    BDV104_CloseReq /StationESD ( BDV104_CloseCmd )

  // ================= station conditions that shut the units down =================
  RUNG scrubber_hh (* LSHH-110 for 1 s: liquid is about to reach the compressors *)
    LSHH110 lshhTmr:TON(PT := T#1S) ( ScrubberHH )

  RUNG discharge_high (* PSH-102 for 2 s: the units come off before PSHH ESDs the station *)
    GE(PT102_Discharge, DischargeHiSP) pshTmr:TON(PT := T#2S) ( DischargeHigh )

  RUNG disch_temp_high (* TSH-105 for 5 s: hot gas damages the pipeline coating *)
    GE(TT105_Discharge, DischTempTripSP) tshTmr:TON(PT := T#5S) ( DischTempHigh )

  // ================= the units =================
  RUNG unit1 (* Unit 1: shutdowns, first-out, alarms, and its output permissives *)
    u1p:UnitProtection(StationESD := StationESD, ScrubberHH := ScrubberHH, DischargeHigh := DischargeHigh,
                       DischTempHigh := DischTempHigh, Reset := PB_Reset, Fired := U1_Fired, Flame := U1_BE_Flame,
                       FailToLight := U1_FailToLight, SeqFault := U1_SeqFault, SurgeAlarm := U1_SurgeAlarm,
                       Speed := U1_SE_Speed, Vibration := U1_VT_Vibration, LubeOil := U1_PT_LubeOil, T5 := U1_TT_T5,
                       VibAlarmSP := VibAlarmSP, VibTripSP := VibTripSP, T5AlarmSP := T5AlarmSP, T5TripSP := T5TripSP,
                       LubeAlarmSP := LubeAlarmSP, LubeTripSP := LubeTripSP, OverspeedSP := OverspeedSP,
                       LubeReq := U1_LubeReq, USVReq := U1_USVReq, UDVReq := U1_UDVReq, VentCloseReq := U1_VentCloseReq,
                       StarterReq := U1_StarterReq, FuelReq := U1_FuelReq, IgnitorReq := U1_IgnitorReq,
                       Trip => U1_Trip, Alarm => U1_Alarm, FirstOut => U1_FirstOut,
                       LubeCmd => U1_LubePumpCmd, USVCmd => U1_USV_OpenCmd, UDVCmd => U1_UDV_OpenCmd,
                       VentCloseCmd => U1_Vent_CloseCmd, StarterCmd => U1_StarterCmd, FuelCmd => U1_FuelValveCmd,
                       IgnitorCmd => U1_IgnitorCmd)

  RUNG unit2 (* Unit 2: the same block, a second instance *)
    u2p:UnitProtection(StationESD := StationESD, ScrubberHH := ScrubberHH, DischargeHigh := DischargeHigh,
                       DischTempHigh := DischTempHigh, Reset := PB_Reset, Fired := U2_Fired, Flame := U2_BE_Flame,
                       FailToLight := U2_FailToLight, SeqFault := U2_SeqFault, SurgeAlarm := U2_SurgeAlarm,
                       Speed := U2_SE_Speed, Vibration := U2_VT_Vibration, LubeOil := U2_PT_LubeOil, T5 := U2_TT_T5,
                       VibAlarmSP := VibAlarmSP, VibTripSP := VibTripSP, T5AlarmSP := T5AlarmSP, T5TripSP := T5TripSP,
                       LubeAlarmSP := LubeAlarmSP, LubeTripSP := LubeTripSP, OverspeedSP := OverspeedSP,
                       LubeReq := U2_LubeReq, USVReq := U2_USVReq, UDVReq := U2_UDVReq, VentCloseReq := U2_VentCloseReq,
                       StarterReq := U2_StarterReq, FuelReq := U2_FuelReq, IgnitorReq := U2_IgnitorReq,
                       Trip => U2_Trip, Alarm => U2_Alarm, FirstOut => U2_FirstOut,
                       LubeCmd => U2_LubePumpCmd, USVCmd => U2_USV_OpenCmd, UDVCmd => U2_UDV_OpenCmd,
                       VentCloseCmd => U2_Vent_CloseCmd, StarterCmd => U2_StarterCmd, FuelCmd => U2_FuelValveCmd,
                       IgnitorCmd => U2_IgnitorCmd)

  // ================= scrubber, aftercooler =================
  RUNG dump (* LV-110 snap-acting level control: opens at DumpOpenSP, closes at DumpCloseSP *)
    [ GE(LT110_Scrubber, DumpOpenSP) | LV110_DumpCmd ] /LE(LT110_Scrubber, DumpCloseSP) ( LV110_DumpCmd )

  RUNG fan1 (* E-301 fan 1, with a dead band so it doesn't short-cycle *)
    [ GE(TT105_Discharge, Fan1OnSP) | E301_Fan1Cmd ] /LE(TT105_Discharge, Fan1OffSP) ( E301_Fan1Cmd )

  RUNG fan2 (* E-301 fan 2 stages on at a higher temperature *)
    [ GE(TT105_Discharge, Fan2OnSP) | E301_Fan2Cmd ] /LE(TT105_Discharge, Fan2OffSP) ( E301_Fan2Cmd )

  // ================= alarms =================
  RUNG lah110 (* LAH-110: scrubber level high, the dump isn't keeping up *)
    GE(LT110_Scrubber, ScrubberHighSP) ( ScrubberHighAlm )

  RUNG pah102 (* PAH-102: discharge pressure high, on the way to PSH *)
    GE(PT102_Discharge, DischargeHiAlmSP) ( DischargeHighAlm )

  RUNG tah105 (* TAH-105: discharge temperature high, on the way to TSH *)
    GE(TT105_Discharge, DischTempAlarmSP) ( DischTempAlm )

  RUNG any_alarm (* the amber stack light *)
    [ ScrubberHighAlm | DischargeHighAlm | DischTempAlm | U1_Alarm | U2_Alarm | ZSO105_PSV | StationStartFail | GD201_Gas ] ( AnyAlarm )

  RUNG any_shutdown (* the red stack light *)
    [ StationESD | U1_Trip | U2_Trip ] ( AnyShutdown )

  // ================= panel lamps (an OIP lamp can only show a PLC output) =================
  RUNG l_online (* station online *)
    StationOnline ( L_StationOnline )
  RUNG l_esd (* station ESD *)
    StationESD ( L_ESD )
  RUNG l_gas (* gas detected, before the 2 s confirmation too *)
    GD201_Gas ( L_GasDetected )
  RUNG l_fire (* fire detected *)
    FD202_Fire ( L_FireDetected )
  RUNG l_scrubber (* scrubber high or high-high *)
    [ ScrubberHighAlm | LSHH110 ] ( L_ScrubberHigh )
  RUNG l_bypass (* bypass open *)
    ZSO103_BV ( L_BypassOpen )
  RUNG l_psv (* PSV lifting *)
    ZSO105_PSV ( L_PSVLifting )
  RUNG l_hi_disch (* high discharge pressure *)
    DischargeHighAlm ( L_HighDischarge )
  RUNG l_suct_ovr (* suction override: PIC-101 is limiting station load, so discharge may sit below setpoint *)
    SuctionOverride ( L_SuctionOverride )
  RUNG u1_l_running (* unit 1 in its sequence *)
    U1_Running ( U1_L_Running )
  RUNG u1_l_loaded (* unit 1 loaded *)
    U1_Loaded ( U1_L_Loaded )
  RUNG u1_l_alarm (* unit 1 alarm *)
    U1_Alarm ( U1_L_Alarm )
  RUNG u1_l_shutdown (* unit 1 shut down *)
    U1_Trip ( U1_L_Shutdown )
  RUNG u1_l_recycle (* unit 1 anti-surge valve open *)
    GT(U1_ZT_ASV, RECYCLE_LAMP) ( U1_L_Recycle )
  RUNG u2_l_running (* unit 2 in its sequence *)
    U2_Running ( U2_L_Running )
  RUNG u2_l_loaded (* unit 2 loaded *)
    U2_Loaded ( U2_L_Loaded )
  RUNG u2_l_alarm (* unit 2 alarm *)
    U2_Alarm ( U2_L_Alarm )
  RUNG u2_l_shutdown (* unit 2 shut down *)
    U2_Trip ( U2_L_Shutdown )
  RUNG u2_l_recycle (* unit 2 anti-surge valve open *)
    GT(U2_ZT_ASV, RECYCLE_LAMP) ( U2_L_Recycle )
END_LD
END_PROGRAM
