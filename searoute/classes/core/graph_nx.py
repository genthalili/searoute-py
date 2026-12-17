import networkx as nx
from . import Graph
from .utils import intersects_linestring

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
    

    def apply_attribute_intersection(self, L, attribute, id):

        for u, v in self.edges():
            if intersects_linestring(u, v, L):
                # add attribute to edge both directions
                self[u][v][attribute] = id
                self[v][u][attribute] = id