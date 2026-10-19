"""Chronological edge-arrival dispatcher; fixed routes, minute-slot capacities.

This is an additional simulator, not a claim of clinical validation. Queues are
nonpreemptive FCFS by edge arrival, with task priority breaking exact ties.
"""
from __future__ import annotations
import heapq
import itertools
from .simulation import SimulationEngine
from .models import FlowResult

class EventSimulationEngine(SimulationEngine):
    def run(self, flows):
        queue, results = [], []
        counter = itertools.count()
        def push(time, flow, state):
            heapq.heappush(queue, (time, -flow.priority_rank, flow.id, next(counter), flow, state))
        for flow in flows:
            steps, nodes, reason = [], [], None
            for k, (origin, dest) in enumerate(zip(flow.stops, flow.stops[1:])):
                a, b = self.network.resolve_stop(origin), self.network.resolve_stop(dest)
                route = self.network.shortest_path(a,b,flow.route_policy) if a is not None and b is not None else None
                if route is None:
                    reason = f"Unroutable leg {origin}->{dest} under {flow.route_policy}"
                    break
                nodes.extend(route.nodes[1:] if nodes else route.nodes)
                steps.extend(('edge', self.network.edge_between(a,b), a,b) for a,b in zip(route.nodes,route.nodes[1:]))
                steps.append(('dwell', float(flow.dwell_after_stop[k+1])))
            if reason:
                results.append(self._failed(flow, flow.start_time, nodes, [], reason))
                continue
            state = dict(steps=steps, index=0, nodes=nodes, segments=[], wait=0., service=0., distance=0., first=None)
            push(float(flow.start_time),flow,state)
        while queue:
            current, _, _, _, flow, state = heapq.heappop(queue)
            if state['index'] == len(state['steps']):
                results.append(FlowResult(id=flow.id, flow_type=flow.flow_type, subtype=flow.subtype,
                    route_policy=flow.route_policy, priority=flow.priority, requested_start=flow.start_time,
                    actual_start=state['first'] if state['first'] is not None else float(flow.start_time),
                    completion_time=current, distance=state['distance'], waiting_time=state['wait'],
                    service_time=state['service'], on_time=current<=flow.deadline_min if flow.deadline_min is not None else None,
                    status='completed',nodes=state['nodes'],segments=state['segments'],stops=flow.stops))
                continue
            step = state['steps'][state['index']]
            state['index'] += 1
            if step[0] == 'dwell':
                if current + step[1] > self.max_time:
                    results.append(self._failed(flow,current,state['nodes'],state['segments'],'Service exceeds simulation horizon'))
                else:
                    state['service'] += step[1]
                    push(current+step[1],flow,state)
                continue
            _,edge,a,b = step
            duration=self._travel_duration(edge.category,edge.distance,flow.speed_units_per_min)
            start=self._reserve(edge.key,current,duration,flow.load_units,flow.route_policy,edge.capacity_per_min)
            if start is None:
                results.append(self._failed(flow,current,state['nodes'],state['segments'],'Capacity queue exceeds simulation horizon'))
                continue
            state['wait'] += start-current
            self.edge_wait[edge.key] += start-current
            if state['first'] is None: state['first']=start
            state['distance'] += edge.distance
            na,nb=self.network.nodes[a],self.network.nodes[b]
            state['segments'].append(dict(a=a,b=b,floor_a=na.floor,floor_b=nb.floor,x1=na.x,y1=na.y,x2=nb.x,y2=nb.y,
                t0=start,t1=start+duration,category=edge.category,elevator=edge.elevator))
            if edge.category=='elevator' and edge.elevator: self.elevator_trips[edge.elevator]+=1
            push(start+duration,flow,state)
        report=self._summarize(flows,sorted(results,key=lambda item:item.id))
        report['engine']='chronological_edge_arrival_v1'
        report['edge_minute_loads']=[dict(a=key[0],b=key[1],minute=m,load=v) for key,values in self.edge_usage.items() for m,v in values.items() if v>0]
        return report
