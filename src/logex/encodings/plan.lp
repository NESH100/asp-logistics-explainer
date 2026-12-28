% ---------------------------------------------------------------------------
% Shipment planning model
%
% Task: put every shipment on one truck so that
%   - the truck drives the shipment's route,
%   - the truck arrives before the shipment's due day,
%   - hazardous goods only travel on certified trucks,
%   - no truck is loaded beyond its capacity,
% and the total cost of the trucks we use is as low as possible.
%
% Instance facts (see instances/demo.lp):
%   shipment(S). weight(S,W). origin(S,A). destination(S,B). due(S,D).
%   hazardous(S).
%   truck(T). capacity(T,C). route(T,A,B). arrives(T,Day). cost(T,C).
%   certified(T).
%
% Explainability trick:
% Every rule that we may want to talk about later is switched on by an
% atom enforce(C), where C is the name of that rule instance, for example
% enforce(capacity(t1)) or enforce(deadline(s3)). The enforce atoms are
% "externals": the Python side decides whether they are true. This lets us
% ask the solver "is the problem still solvable if I drop these rules?"
% without grounding the program again, and it lets the solver tell us
% which rules were involved when there is no solution (an unsat core).
% ---------------------------------------------------------------------------

% ---- names of all rule instances that can be switched on/off --------------

constraint(delivered(S)) :- shipment(S).
constraint(route(S))     :- shipment(S).
constraint(deadline(S))  :- shipment(S), due(S,_).
constraint(hazmat(S))    :- hazardous(S).
constraint(capacity(T))  :- truck(T).

% Decisions made by the user in the interactive mode.
%   pin(S,T)    : "S must go on T"
%   forbid(S,T) : "S must not go on T"
%   whatif(S,T) : same as pin, but only used inside a why-not question
constraint(pin(S,T))    :- shipment(S), truck(T).
constraint(forbid(S,T)) :- shipment(S), truck(T).
constraint(whatif(S,T)) :- shipment(S), truck(T).

#external enforce(C) : constraint(C).

% ---- the decision: which truck carries which shipment ---------------------

% A shipment goes on at most one truck. "At least one" is a rule of its own
% (delivered/1 below), so that it can also show up in an explanation.
{ assign(S,T) : truck(T) } 1 :- shipment(S).

shipped(S) :- assign(S,_).

% ---- rules ----------------------------------------------------------------

% Every shipment has to be shipped.
:- enforce(delivered(S)), shipment(S), not shipped(S).

% The truck has to drive the shipment's route.
:- enforce(route(S)), assign(S,T),
   origin(S,A), destination(S,B), not route(T,A,B).

% The truck has to arrive no later than the due day.
:- enforce(deadline(S)), assign(S,T), due(S,D), arrives(T,Day), Day > D.

% Hazardous goods only on certified trucks.
:- enforce(hazmat(S)), assign(S,T), not certified(T).

% Total weight on a truck must not exceed its capacity.
:- enforce(capacity(T)), truck(T), capacity(T,C),
   #sum { W,S : assign(S,T), weight(S,W) } > C.

% User decisions.
:- enforce(pin(S,T)),    not assign(S,T).
:- enforce(forbid(S,T)), assign(S,T).
:- enforce(whatif(S,T)), not assign(S,T).

% ---- objective ------------------------------------------------------------

used(T) :- assign(_,T).

% Pay for every truck that leaves with at least one shipment.
#minimize { C,T : used(T), cost(T,C) }.

#show assign/2.
