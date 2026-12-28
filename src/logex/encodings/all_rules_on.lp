% Switch on every rule of the problem (but none of the user decisions).
% Only needed when running clingo by hand, for example:
%   python -m clingo src/logex/encodings/plan.lp src/logex/encodings/all_rules_on.lp instances/demo.lp
% The Python code does the same thing through assumptions instead.

enforce(delivered(S)) :- constraint(delivered(S)).
enforce(route(S))     :- constraint(route(S)).
enforce(deadline(S))  :- constraint(deadline(S)).
enforce(hazmat(S))    :- constraint(hazmat(S)).
enforce(capacity(T))  :- constraint(capacity(T)).
