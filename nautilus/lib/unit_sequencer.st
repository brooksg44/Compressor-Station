(* Gas turbine / centrifugal compressor unit: the start and stop sequence, one instance per unit
   (sequence.st). Gas_Pipeline_Control_Processes.md section 2.2.

   The sequence only ASKS: every output is a request (..Req) that protection.ld turns into a command, or
   refuses. A shutdown (Trip, latched in protection.ld) takes the unit to SHUTDOWN from any step.

      0 STOPPED ──Start──► 1 PRELUBE ──lube ok 5 s──► 2 PURGE ──USV open, 10 s──► 3 PRESSURIZE
        ──vent closed, case = header──► 4 OPEN DISCHARGE ──UDV open and the station DV open──► 5 CRANK
        ──speed ≥ 20 % for 8 s──► 6 IGNITE ──flame──► 7 ACCELERATE ──idle speed──► 8 WARM-UP ──20 s──► 9 LOADED
      9 LOADED ──Stop──► 10 UNLOAD ──at idle──► 11 COOLDOWN ──20 s──► 12 RUNDOWN ──speed < 5 %──► 13 POSTLUBE ──20 s──► 0
      Stop before light-off (1 to 5) goes straight to POSTLUBE; Stop while fired (6 to 8) to RUNDOWN.
      Any step ──Trip──► 20 SHUTDOWN: fuel off, valves closed, vent open (blowdown), postlube.
      20 SHUTDOWN ──trip reset, stopped, postlube done──► 0

   Times are shortened for the simulation; a real unit purges, warms up and cools down for minutes. *)
FUNCTION_BLOCK UnitSequencer
VAR_INPUT
    Start : BOOL;           (* start request; the rising edge starts the unit *)
    Stop : BOOL;            (* stop request, level *)
    Trip : BOOL;            (* latched shutdown from protection *)
    StationReady : BOOL;    (* station pressurized: units may start *)
    StationDVOpen : BOOL;   (* DV-102 open: there is somewhere to send the gas *)
    LubeOil : REAL;         (* psig *)
    Speed : REAL;           (* % *)
    UnitSuction : REAL;     (* psig, the compressor case *)
    HeaderSuction : REAL;   (* psig, the station suction header *)
    IdleSpeed : REAL;       (* % *)
    Flame : BOOL;
    USVOpen : BOOL;
    UDVOpen : BOOL;
    VentClosed : BOOL;
END_VAR
VAR_OUTPUT
    Step : INT;
    LubeReq, USVReq, UDVReq, VentCloseReq, StarterReq, FuelReq, IgnitorReq : BOOL;
    SeqSpeed : REAL;        (* speed reference while not loaded *)
    Loaded : BOOL;          (* step 9: the station controls speed, anti-surge controls the valve *)
    Fired : BOOL;           (* a flame is expected *)
    Running : BOOL;         (* in the start/stop sequence *)
    Available : BOOL;       (* stopped and not shut down *)
    ASCForce : BOOL;        (* hold the anti-surge valve fully open *)
    FailToLight : BOOL;
    SeqFault : BOOL;        (* a start step timed out *)
END_VAR
VAR CONSTANT
    STOPPED : INT := 0;
    PRELUBE : INT := 1;
    PURGE : INT := 2;
    PRESSURIZE : INT := 3;
    OPEN_DISCHARGE : INT := 4;
    CRANK : INT := 5;
    IGNITE : INT := 6;
    ACCELERATE : INT := 7;
    WARMUP : INT := 8;
    LOADED_STEP : INT := 9;
    UNLOAD : INT := 10;
    COOLDOWN : INT := 11;
    RUNDOWN : INT := 12;
    POSTLUBE : INT := 13;
    SHUTDOWN : INT := 20;
    LUBE_OK : REAL := 20.0;          (* psig *)
    CRANK_SPEED : REAL := 20.0;      (* % *)
    STARTER_CUTOUT : REAL := 50.0;   (* % *)
    STOPPED_SPEED : REAL := 5.0;     (* % *)
    AT_IDLE : REAL := 2.0;           (* % either side of idle *)
    EQUALIZED : REAL := 15.0;        (* psi, case to header *)
END_VAR
VAR
    prevStep : INT;
    inStep : TON;       (* time in the current step: restarts on every step change *)
    lubeOk : TON;
    crankOk : TON;
    startEdge : R_TRIG;
END_VAR

startEdge(CLK := Start);
inStep(IN := (Step = prevStep), PT := T#24H);
prevStep := Step;
lubeOk(IN := (Step = PRELUBE) AND (LubeOil >= LUBE_OK), PT := T#5S);
crankOk(IN := (Step = CRANK) AND (Speed >= CRANK_SPEED), PT := T#8S);

(* a shutdown wins over everything else *)
IF Trip AND (Step <> STOPPED) AND (Step <> SHUTDOWN) THEN
    Step := SHUTDOWN;
END_IF;

(* a stop: before light-off there is nothing to cool, so postlube and vent; once fired, run down; loaded, unload *)
IF Stop THEN
    IF (Step >= PRELUBE) AND (Step <= CRANK) THEN
        Step := POSTLUBE;
    ELSIF (Step >= IGNITE) AND (Step <= WARMUP) THEN
        Step := RUNDOWN;
    ELSIF Step = LOADED_STEP THEN
        Step := UNLOAD;
    END_IF;
END_IF;

SeqFault := FALSE;
FailToLight := FALSE;
CASE Step OF
    STOPPED:
        IF startEdge.Q AND StationReady AND NOT Trip AND NOT Stop THEN Step := PRELUBE; END_IF;
    PRELUBE:
        IF lubeOk.Q THEN Step := PURGE;
        ELSIF inStep.ET >= T#20S THEN SeqFault := TRUE; END_IF;
    PURGE:
        IF USVOpen AND (inStep.ET >= T#10S) THEN Step := PRESSURIZE;
        ELSIF inStep.ET >= T#30S THEN SeqFault := TRUE; END_IF;
    PRESSURIZE:
        IF VentClosed AND (ABS(UnitSuction - HeaderSuction) < EQUALIZED) AND (inStep.ET >= T#2S) THEN Step := OPEN_DISCHARGE;
        ELSIF inStep.ET >= T#30S THEN SeqFault := TRUE; END_IF;
    OPEN_DISCHARGE:
        IF UDVOpen AND StationDVOpen THEN Step := CRANK;
        ELSIF inStep.ET >= T#60S THEN SeqFault := TRUE; END_IF;
    CRANK:
        IF crankOk.Q THEN Step := IGNITE;
        ELSIF inStep.ET >= T#30S THEN SeqFault := TRUE; END_IF;
    IGNITE:
        IF Flame THEN Step := ACCELERATE;
        ELSIF inStep.ET >= T#6S THEN FailToLight := TRUE; END_IF;
    ACCELERATE:
        IF Speed >= IdleSpeed - AT_IDLE THEN Step := WARMUP;
        ELSIF inStep.ET >= T#40S THEN SeqFault := TRUE; END_IF;
    WARMUP:
        IF inStep.ET >= T#20S THEN Step := LOADED_STEP; END_IF;
    LOADED_STEP:
        ;   (* stays loaded until a stop or a shutdown *)
    UNLOAD:
        IF (Speed <= IdleSpeed + AT_IDLE) OR (inStep.ET >= T#30S) THEN Step := COOLDOWN; END_IF;
    COOLDOWN:
        IF inStep.ET >= T#20S THEN Step := RUNDOWN; END_IF;
    RUNDOWN:
        IF Speed < STOPPED_SPEED THEN Step := POSTLUBE; END_IF;
    POSTLUBE:
        IF inStep.ET >= T#20S THEN Step := STOPPED; END_IF;
    SHUTDOWN:
        IF NOT Trip AND (Speed < STOPPED_SPEED) AND (inStep.ET >= T#20S) THEN Step := STOPPED; END_IF;
ELSE
    Step := SHUTDOWN;   (* a corrupt step *)
END_CASE;

(* requests, from the step this scan ends in *)
LubeReq := ((Step >= PRELUBE) AND (Step <= POSTLUBE)) OR ((Step = SHUTDOWN) AND ((Speed >= STOPPED_SPEED) OR (inStep.ET < T#20S)));
USVReq := (Step >= PURGE) AND (Step <= COOLDOWN);
UDVReq := (Step >= OPEN_DISCHARGE) AND (Step <= COOLDOWN);
VentCloseReq := (Step >= PRESSURIZE) AND (Step <= RUNDOWN);
StarterReq := (Step = CRANK) OR (Step = IGNITE) OR ((Step = ACCELERATE) AND (Speed < STARTER_CUTOUT));
FuelReq := (Step >= IGNITE) AND (Step <= COOLDOWN);
IgnitorReq := Step = IGNITE;
Fired := (Step >= ACCELERATE) AND (Step <= COOLDOWN);
Loaded := Step = LOADED_STEP;
Running := (Step >= PRELUBE) AND (Step <= POSTLUBE);
Available := (Step = STOPPED) AND NOT Trip;
ASCForce := NOT Loaded;
IF (Step = ACCELERATE) OR (Step = WARMUP) OR (Step = UNLOAD) OR (Step = COOLDOWN) THEN
    SeqSpeed := IdleSpeed;
ELSE
    SeqSpeed := 0.0;
END_IF;
END_FUNCTION_BLOCK
