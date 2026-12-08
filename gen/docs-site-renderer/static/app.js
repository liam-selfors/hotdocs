// DAG view for the docs site: pure layout and filtering, plus browser wiring.

const COLUMNS = new Map([
  ["capability", 0],
  ["component", 1],
  ["var", 2],
]);

const EDGE_CLASSES = new Map([
  ["depends_on", "edge-depends-on"],
  ["realizes", "edge-realizes"],
]);

const SVG_NS = "http://www.w3.org/2000/svg";

export function layoutGraph(nodes, edges) {
  const counts = [0, 0, 0, 0];
  const placed = [];
  const byId = new Map();
  for (const node of nodes) {
    const column = COLUMNS.has(node.type) ? COLUMNS.get(node.type) : 3;
    const row = counts[column];
    counts[column] = row + 1;
    const x = 120 + 260 * column;
    const y = 30 + 40 * row;
    const laid = { id: node.id, x: x, y: y, labelX: x + 12, labelY: y + 4 };
    placed.push(laid);
    byId.set(node.id, laid);
  }
  const drawn = [];
  edges.forEach(function (edge, index) {
    if (byId.has(edge.from) && byId.has(edge.to)) {
      const source = byId.get(edge.from);
      const target = byId.get(edge.to);
      drawn.push({
        index: index,
        from: edge.from,
        to: edge.to,
        x1: source.x,
        y1: source.y,
        x2: target.x,
        y2: target.y,
        class: EDGE_CLASSES.has(edge.kind) ? EDGE_CLASSES.get(edge.kind) : "edge-other",
      });
    }
  });
  const tallest = Math.max(1, ...counts);
  return { width: 1100, height: 60 + 40 * tallest, nodes: placed, edges: drawn };
}

export function filterGraph(nodes, edges, query) {
  const needle = query.toLowerCase();
  const entries = [];
  const visible = new Map();
  for (const node of nodes) {
    const hidden = !node.id.toLowerCase().includes(needle);
    entries.push([node.id, hidden]);
    visible.set(node.id, !hidden);
  }
  const hiddenEdges = edges.map(function (edge) {
    return !(visible.get(edge.from) === true && visible.get(edge.to) === true);
  });
  return { hiddenNodes: Object.fromEntries(entries), hiddenEdges: hiddenEdges };
}

export function init(document) {
  const nodeItems = Array.from(document.querySelectorAll("#nodes .node"));
  const edgeItems = Array.from(document.querySelectorAll("#edges .edge"));
  const nodes = [];
  for (const item of nodeItems) {
    nodes.push({ id: item.getAttribute("data-id"), type: item.getAttribute("data-type") });
  }
  const edges = [];
  for (const item of edgeItems) {
    edges.push({
      from: item.getAttribute("data-from"),
      to: item.getAttribute("data-to"),
      kind: item.getAttribute("data-kind"),
    });
  }
  const layout = layoutGraph(nodes, edges);
  const svg = document.querySelector("svg#dag");
  svg.setAttribute("width", layout.width);
  svg.setAttribute("height", layout.height);
  const lines = [];
  for (const edge of layout.edges) {
    const line = document.createElementNS(SVG_NS, "line");
    line.setAttribute("x1", edge.x1);
    line.setAttribute("y1", edge.y1);
    line.setAttribute("x2", edge.x2);
    line.setAttribute("y2", edge.y2);
    line.setAttribute("class", edge.class);
    svg.appendChild(line);
    lines.push({ index: edge.index, element: line });
  }
  const marks = [];
  for (const [position, node] of layout.nodes.entries()) {
    const href = nodeItems[position].querySelector("a").getAttribute("href");
    const group = document.createElementNS(SVG_NS, "g");
    const link = document.createElementNS(SVG_NS, "a");
    link.setAttribute("href", href);
    const circle = document.createElementNS(SVG_NS, "circle");
    circle.setAttribute("cx", node.x);
    circle.setAttribute("cy", node.y);
    circle.setAttribute("r", 8);
    const label = document.createElementNS(SVG_NS, "text");
    label.setAttribute("x", node.labelX);
    label.setAttribute("y", node.labelY);
    label.textContent = node.id;
    link.appendChild(circle);
    link.appendChild(label);
    group.appendChild(link);
    svg.appendChild(group);
    marks.push({ id: node.id, item: nodeItems[position], element: group });
  }
  const search = document.querySelector("#search");
  search.addEventListener("input", function () {
    const result = filterGraph(nodes, edges, search.value);
    for (const mark of marks) {
      mark.item.classList.toggle("hidden", result.hiddenNodes[mark.id]);
      mark.element.classList.toggle("hidden", result.hiddenNodes[mark.id]);
    }
    for (const [position, item] of edgeItems.entries()) {
      item.classList.toggle("hidden", result.hiddenEdges[position]);
    }
    for (const line of lines) {
      line.element.classList.toggle("hidden", result.hiddenEdges[line.index]);
    }
  });
}
