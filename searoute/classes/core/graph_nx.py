import networkx as nx
from . import Graph

class GraphNx(Graph, nx.Graph, backend="networkx"):
    pass

    def bidirectional_dijkstra(self, source, target, weight="weight"):
        return nx.bidirectional_dijkstra(self, source, target, weight)

    def astar_path(self, source, target, heuristic=None, weight="weight"):
        # get path from astar function
        g_path = nx.astar_path(self, source, target, heuristic=heuristic, weight=weight)
        
        # measure weight, can be inf
        total_ln = sum(weight(u, v, self[u][v]) for u, v in zip(g_path[:-1], g_path[1:]))
        return total_ln, g_path