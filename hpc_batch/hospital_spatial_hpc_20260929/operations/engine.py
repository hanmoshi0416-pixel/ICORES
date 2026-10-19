"""Exact extracted simulation classes; sources and hashes in engine_sources.json."""
from pathlib import Path
import sys,heapq,itertools,math,hashlib
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'vendor/src'))
from mf_hflp.sim.event_simulation import EventSimulationEngine
from mf_hflp.sim.models import RoutePlan,FlowResult
r=SimpleNamespace(EventSimulationEngine=EventSimulationEngine)

class RoutingEngine(r.EventSimulationEngine):
 def __init__(self,net,config,prior=None):
  super().__init__(net);self.config=config;self.prior=prior or {};self.cache={}
 def route(self,flow,a,b):
  if a is None or b is None:return None
  key=(a,b,flow.route_policy,flow.speed_units_per_min)
  if key in self.cache:return self.cache[key]
  if self.config['kind']=='distance':ans=self.network.shortest_path(a,b,flow.route_policy)
  else:
   queue=[(0.,a)];dist={a:0.};prev={}
   while queue:
    cost,node=heapq.heappop(queue)
    if cost>dist.get(node,float('inf')):continue
    if node==b:break
    for nxt,edge in self.network.adjacency.get(node,[]):
     if not edge.permits(flow.route_policy):continue
     duration=self._travel_duration(edge.category,edge.distance,flow.speed_units_per_min)
     prior=self.prior.get('|'.join(edge.key),{})
     opposite=prior.get('dirty',0) if flow.route_policy in {'clean','clinical','public'} else prior.get('clean_public',0) if flow.route_policy in {'dirty','restricted'} else 0
     weight=duration*(1+self.config['alpha']*prior.get('utilization',0)+self.config['beta']*opposite)
     value=cost+weight
     if value<dist.get(nxt,float('inf'))-1e-12:dist[nxt]=value;prev[nxt]=node;heapq.heappush(queue,(value,nxt))
   if b not in dist:ans=None
   else:
    ns=[b]
    while ns[-1]!=a:ns.append(prev[ns[-1]])
    ns.reverse();ans=RoutePlan(ns,sum(self.network.edge_between(i,j).distance for i,j in zip(ns,ns[1:])))
  self.cache[key]=ans;return ans

 def run(self, flows):
     queue, results = [], []
     counter = itertools.count()
     def push(time, flow, state):
         heapq.heappush(queue, (time, -flow.priority_rank, flow.id, next(counter), flow, state))
     for flow in flows:
         steps, nodes, reason = [], [], None
         for k, (origin, dest) in enumerate(zip(flow.stops, flow.stops[1:])):
             a, b = self.network.resolve_stop(origin), self.network.resolve_stop(dest)
             route = self.route(flow,a,b)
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

class QuantumEngine(r.EventSimulationEngine):
    def __init__(self,network,dt):super().__init__(network);self.dt=dt
    def _travel_duration(self,category,distance,speed):
        raw=distance if category=='elevator' else distance/max(speed*.75,.1) if category=='elevator_lobby' else distance/speed
        return self.dt*max(1,math.ceil(raw/self.dt))
    def _reserve(self,edge_key,earliest,duration,load,policy,capacity):
        span=round(duration/self.dt);first=math.ceil(earliest/self.dt)
        for start in range(first,math.floor(self.max_time/self.dt)-span+1):
            if all(self.edge_usage[edge_key][s]+load<=capacity+1e-9 for s in range(start,start+span)):
                for s in range(start,start+span):self.edge_usage[edge_key][s]+=load;self.edge_policies[edge_key][s].add(policy)
                self.edge_flow_count[edge_key]+=1
                return start*self.dt
        return None
    def _conflicts(self):return {k:v*self.dt for k,v in super()._conflicts().items()}
    def run(self,flows):
        out=super().run(flows);out['engine']='chronological_variable_quantum_v1';out['time_step_min']=self.dt
        for row in out['edge_minute_loads']:row['minute']*=self.dt
        return out

q=SimpleNamespace(QuantumEngine=QuantumEngine)

class QuantumRouting(RoutingEngine):
 def __init__(self,net,config,prior,dt):super().__init__(net,config,prior);self.dt=dt
 _travel_duration=q.QuantumEngine._travel_duration
 _reserve=q.QuantumEngine._reserve
 def _conflicts(self):return {k:v*self.dt for k,v in super()._conflicts().items()}

class Engine(QuantumRouting):
 def __init__(self,net,rule,prior,seed,alpha=1):
  super().__init__(net,dict(kind='time',alpha=alpha,beta=0),prior,.25);self.rule=rule;self.seed=seed;self.alpha=alpha
 def route(self,flow,a,b):
  if a is None or b is None:return None
  key=(a,b,flow.route_policy,flow.speed_units_per_min)
  if key in self.cache:return self.cache[key]
  if self.rule=='distance':ans=self.network.shortest_path(a,b,flow.route_policy)
  else:
   pq=[(0.,a)];dist={a:0.};prev={}
   while pq:
    c,node=heapq.heappop(pq)
    if c>dist.get(node,float('inf')):continue
    if node==b:break
    for nxt,e in self.network.adjacency[node]:
     if not e.permits(flow.route_policy):continue
     t=self._travel_duration(e.category,e.distance,flow.speed_units_per_min);u=self.prior.get('|'.join(e.key),{}).get('utilization',0.)
     w=t
     if self.rule=='linear':w=t*(1+self.alpha*u)
     elif self.rule=='slack':w=t/(1-min(u,.95))
     elif self.rule=='convex':w=t*(1+u)**4
     elif self.rule=='tie':w=t+1e-8*int(hashlib.sha256(f'{e.key}|{self.seed}|{flow.route_policy}'.encode()).hexdigest()[:12],16)/16**12
     v=c+w
     if v<dist.get(nxt,float('inf'))-1e-12:dist[nxt]=v;prev[nxt]=node;heapq.heappush(pq,(v,nxt))
   if b not in dist:ans=None
   else:
    ns=[b]
    while ns[-1]!=a:ns.append(prev[ns[-1]])
    ns.reverse();ans=RoutePlan(ns,sum(self.network.edge_between(i,j).distance for i,j in zip(ns,ns[1:])))
  self.cache[key]=ans;return ans
