from collections import defaultdict

try:
    from igraph import Graph as IGraph
except ImportError:
    class IGraph:
        def __init__(self, *args, **kwargs):
            raise ImportError(
                "igraph is not installed. Please install it to use with backend='igraph'."
            )

from . import Graph
from .utils import intersects_linestring


def path_ix_to_name(g, path):
    """
    Convert vertex indices to vertex names
    """
    return [g.vs[ix]["name"] for ix in path]


def avoid_passages(g, avoid=None):
    base_weights = g.es["weight"]

    if not avoid:
        return base_weights

    weights = base_weights.copy()
    passage_to_edges = g.passage_to_edges

    for passage in avoid:
        for eid in passage_to_edges.get(passage, ()):
            weights[eid] = float("inf")

    return weights


class NodeAccessor:
    def __init__(self, graph):
        self.graph = graph

    def __getitem__(self, key):
        """
        O(1) lookup using name_to_idx
        """
        if isinstance(key, int):
            return self.graph.vs[key].attributes()

        idx = self.graph.name_to_idx[key]
        return self.graph.vs[idx].attributes()

    def __iter__(self):
        return iter(range(self.graph.vcount()))

    def __call__(self, data=False):
        if data:
            return [
                (v["name"], v.attributes())
                for v in self.graph.vs
            ]
        return [v["name"] for v in self.graph.vs]


class EdgeAccessor:
    def __init__(self, graph):
        self.graph = graph

    def __getitem__(self, key):
        """
        Access edge by:
        - integer index -> edge attributes
        - tuple(source, target) -> edge attributes
        """

        # Access by edge index
        if isinstance(key, int):
            return self.graph.es[key].attributes()

        # Access by (source, target)
        if isinstance(key, tuple) and len(key) == 2:
            source, target = key

            # Convert names → indices if needed
            if isinstance(source, str):
                source = self.graph.name_to_idx[source]
            if isinstance(target, str):
                target = self.graph.name_to_idx[target]

            edge_id = self.graph.get_eid(source, target)
            return self.graph.es[edge_id].attributes()

        raise KeyError(f"Invalid edge key: {key}")

    def __iter__(self):
        """
        Iterate over edge indices
        """
        return iter(range(self.graph.ecount()))

    def __call__(self, data=False):
        """
        Similar to NetworkX:
        
        graph.edges() -> [(u, v), ...]
        graph.edges(data=True) -> [(u, v, attrs), ...]
        """

        edges = []

        for e in self.graph.es:
            source = self.graph.vs[e.source]["name"]
            target = self.graph.vs[e.target]["name"]

            if data:
                edges.append(
                    (source, target, e.attributes())
                )
            else:
                edges.append((source, target))

        return edges



class GraphIG(Graph, IGraph, backend="igraph"):
    def __init__(self, *args, **kwargs):
        """
        Optimized igraph wrapper
        """
        self.name_to_idx = {}
        self.graph = {}

        # use set for O(1) membership lookup
        self.restrictions = set()

        #cache weights for fast access during pathfinding
        self.passage_to_edges = defaultdict(list)

        super().__init__(*args, **kwargs)

    # ---------------------------
    # NODE CREATION (optimized)
    # ---------------------------
    @property
    def _node(self):
        raise NotImplementedError("This is a setter-only property.")

    @_node.setter
    def _node(self, nodes: dict):
        """
        Bulk insert vertices (much faster than add_vertex loop)
        """

        names = list(nodes.keys())

        # Add all vertices at once
        self.add_vertices(len(names))

        # Set vertex names
        self.vs["name"] = names

        # Build fast lookup dict
        self.name_to_idx = {
            name: i for i, name in enumerate(names)
        }

        # Collect all attribute keys
        all_keys = set()
        for attrs in nodes.values():
            all_keys.update(attrs.keys())

        # Assign attributes in bulk
        for key in all_keys:
            if key == "name":
                continue

            self.vs[key] = [
                nodes[name].get(key)
                for name in names
            ]

    # ---------------------------
    # EDGE CREATION (optimized)
    # ---------------------------
    @property
    def _adj(self):
        raise NotImplementedError("This is a setter-only property.")

    @_adj.setter
    def _adj(self, edges_set: dict):
        """
        Bulk insert edges + attributes
        """

        if not self.name_to_idx:
            raise ValueError(
                "Vertices must be set before setting edges."
            )

        edges = []
        attrs_list = []  # one dict per edge, in order

        for u, targets in edges_set.items():
            u_idx = self.name_to_idx[u]

            for v, attr in targets.items():
                v_idx = self.name_to_idx[v]

                edges.append((u_idx, v_idx))
                attrs_list.append(attr)  # store the full attr dict for this edge

        
        self.add_edges(edges)

        # Collect all keys across all edges
        all_keys = set(key for attr in attrs_list for key in attr)

        # Transpose: for each key, get value from each edge (None if missing)
        for key in all_keys:
            atrs = []

            for eid, attr in enumerate(attrs_list):
                val = attr.get(key, None)
                atrs.append(val)
    
                if key == "passage" and val is not None:
                    self.passage_to_edges[val].append(eid)

            self.es[key] = atrs


            #self.es[key] = [attr.get(key, None) for attr in attrs_list]


    def __contains__(self, node):
        return node in self.name_to_idx
    
    def add_node(self, node_name, **attrs):
        """
        Add a single node, mimicking NetworkX's G.add_node(name, **attrs).
        Updates name_to_idx and vertex attributes in place.
        """
        if node_name in self.name_to_idx:
            # Node exists — just update attributes
            idx = self.name_to_idx[node_name]
            for key, val in attrs.items():
                self.vs[idx][key] = val
            return

        # Add new vertex
        self.add_vertex(name=node_name, **attrs)
        self.name_to_idx[node_name] = self.vcount() - 1


    def add_edge(self, u, v, **attrs):
        """
        Add a single edge, mimicking NetworkX's G.add_edge(u, v, **attrs).
        Implicitly creates nodes if they don't exist.
        """
        # NetworkX silently creates missing nodes
        if u not in self.name_to_idx:
            self.add_node(u)
        if v not in self.name_to_idx:
            self.add_node(v)

        u_idx = self.name_to_idx[u]
        v_idx = self.name_to_idx[v]

        # Check if edge already exists — update attrs if so
        try:
            eid = self.get_eid(u_idx, v_idx)
            for key, val in attrs.items():
                self.es[eid][key] = val
            return
        except Exception:
            pass  # edge doesn't exist yet, proceed

        # Add the edge
        super().add_edge(u_idx, v_idx, **attrs)

        # Keep passage_to_edges cache in sync
        eid = self.ecount() - 1
        if "passage" in attrs and attrs["passage"] is not None:
            self.passage_to_edges[attrs["passage"]].append(eid)

    # ---------------------------
    # NODE ACCESS
    # ---------------------------
    @property
    def nodes(self):
        return NodeAccessor(self)

    # ---------------------------
    # EDGE ACCESS
    # ---------------------------
    @property
    def edges(self):
        return EdgeAccessor(self)

    # ---------------------------
    # SUBGRAPH
    # ---------------------------
    def subgraph(self, node_names):
        nodes = [
            self.name_to_idx[name]
            for name in node_names
            if name in self.name_to_idx
        ]
        return super().subgraph(nodes)


    def get_edge_data(self, u, v, default=None):
        """
        Same behavior as NetworkX:
        G.get_edge_data(u, v, default=None)
        """

        try:
            u_ix = self.name_to_idx[u]

            v_ix = self.name_to_idx[v]

            edge_id = self.get_eid(u_ix, v_ix)
            return self.es[edge_id].attributes()

        except Exception:
            return default


    # -----------------------------------
    # SHORTEST PATH
    # -----------------------------------
    def bidirectional_dijkstra(self, source, target, weight="weight"):
        """
        Optimized shortest path:
        - only runs Dijkstra once
        - uses cached weights
        """

        source_idx = self.name_to_idx[source]
        target_idx = self.name_to_idx[target]

        weights = avoid_passages(self, self.restrictions)

        edge_paths = self.get_shortest_paths(
            source_idx,
            to=target_idx,
            weights=weights,
            mode="out",
            output="epath",
            algorithm="dijkstra"
        )

        edge_path = edge_paths[0]

        if not edge_path:
            return float("inf"), []

        # Calculate distance directly from edge IDs
        total_distance = sum(weights[eid] for eid in edge_path)

        # Reconstruct vertex path
        path_idx = [source_idx]
        current = source_idx

        for eid in edge_path:
            edge = self.es[eid]

            if edge.source == current:
                current = edge.target
            elif edge.target == current:
                current = edge.source
            else:
                raise RuntimeError("Invalid edge path")

            path_idx.append(current)

        if total_distance == float("inf"):
            return float("inf"), []

        return total_distance, path_ix_to_name(self, path_idx)

    # -----------------------------------
    # A*
    # -----------------------------------
    def astar_path(self, source, target, heuristic=None, weight="weight"):
        """
        Optimized shortest path:
        - only runs A* once
        - uses cached weights
        """

        return self.bidirectional_dijkstra( source, target, weight)



    def apply_attribute_intersection(self, L, attribute, id):

        if attribute is None or id is None:
            return

        for edge in self.es:
            u_idx, v_idx = edge.tuple

            # Recover original node identifiers
            u = self.vs[u_idx]["name"]
            v = self.vs[v_idx]["name"]

            if intersects_linestring(u, v, L):
                # Apply the attribute to the edge
                edge[attribute] = id

                e_id = edge.index
                # Update the passage_to_edges mapping
                if attribute == "passage" and e_id not in self.passage_to_edges[id]:
                    self.passage_to_edges[id].append(e_id)
