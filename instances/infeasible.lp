% Same network as demo.lp plus one urgent, heavy shipment (s7).
% Only t1 reaches Toulouse from Hamburg by day 2, and t1 cannot carry
% both s7 and the hazardous s2, so there is no valid plan.

shipment(s1). weight(s1,8). origin(s1,hamburg). destination(s1,toulouse). due(s1,3).
shipment(s2). weight(s2,6). origin(s2,hamburg). destination(s2,toulouse). due(s2,2).
hazardous(s2).
shipment(s3). weight(s3,5). origin(s3,hamburg). destination(s3,toulouse). due(s3,4).
shipment(s4). weight(s4,9). origin(s4,bremen).  destination(s4,toulouse). due(s4,3).
shipment(s5). weight(s5,10). origin(s5,hamburg). destination(s5,seville). due(s5,5).
shipment(s6). weight(s6,4). origin(s6,bremen).  destination(s6,toulouse). due(s6,2).
hazardous(s6).
shipment(s7). weight(s7,15). origin(s7,hamburg). destination(s7,toulouse). due(s7,2).

truck(t1). capacity(t1,20). route(t1,hamburg,toulouse). arrives(t1,2). cost(t1,400).
certified(t1).
truck(t2). capacity(t2,12). route(t2,hamburg,toulouse). arrives(t2,3). cost(t2,250).
truck(t3). capacity(t3,15). route(t3,bremen,toulouse).  arrives(t3,2). cost(t3,300).
certified(t3).
truck(t4). capacity(t4,18). route(t4,hamburg,seville).  arrives(t4,4). cost(t4,500).
