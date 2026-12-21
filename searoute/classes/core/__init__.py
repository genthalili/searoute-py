
class Graph:
    _backends = {}
    _combined = {}          # cache of dynamically built classes

    def __init_subclass__(cls, backend=None, **kwargs):
        super().__init_subclass__(**kwargs)
        if backend:
            Graph._backends[backend] = cls

    def __new__(cls, *args, backend="networkx", **kwargs):
        try:
            backend_cls = Graph._backends[backend]
        except KeyError:
            raise ValueError(
                f"Unknown backend {backend!r}, use one of {list(Graph._backends)}"
            ) from None

        if cls is Graph:
            target = backend_cls
        elif any(b in cls.__mro__ for b in Graph._backends.values()):
            target = cls    # already has a backend (e.g. GraphNx, or Marnet[networkx])
        else:
            key = (cls, backend_cls)
            if key not in Graph._combined:
                Graph._combined[key] = type(
                    f"{cls.__name__}[{backend}]", (cls, backend_cls), {}
                )
            target = Graph._combined[key]

        # call the next __new__ after Graph in the *target's* MRO (IGraph / object)
        return super(Graph, target).__new__(target)

    def __init__(self, *args, backend=None, **kwargs):
        super().__init__(*args, **kwargs)   # reaches IGraph.__init__ / nx.Graph.__init__


    def apply_attribute_intersection(self, L, attribute, id):
        """
        Apply an attribute to graph edges intersecting LineString L.

        Parameters
        ----------
        L : list[tuple[float, float]]
            LineString coordinates (lon, lat).
        attribute : str
            Edge attribute to assign.
        id : Any
            Attribute value.
        """
        raise NotImplementedError

from .graph_ig import GraphIG      # importing registers the backend
from .graph_nx import GraphNx      # importing registers the backend


__all__ = [
   "Graph", "GraphIG", "GraphNx",
]