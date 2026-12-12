// DAG view for the docs site: pure layout and filter functions, plus init
// wiring them to the page.

const SVG_NS = "http://www.w3.org/2000/svg";

function columnOf(type) {
  if (type === "capability") {
    return 0;
  }
  if (type === "component") {
    return 1;
  }
  if (type === "var") {
    return 2;
  }
  return 3;
}

function edgeClass(kind) {
  if (kind === "depends_on") {
    return "edge-depends-on";
  }
  if (kind === "realizes") {
    return "edge-realizes";
  }
  return "edge-other";
}

export function layoutGraph(nodes, edges) {
  const counts = [0, 0, 0, 0];
  const positions = new Map();
  const laidNodes = [];
  for (const node of nodes) {
    const column = columnOf(node.type);
    const row = counts[column];
    counts[column] = row + 1;
    const x = 120 + 260 * column;
    const y = 30 + 40 * row;
    positions.set(node.id, { x: x, y: y });
    laidNodes.push({ id: node.id, x: x, y: y, labelX: x + 12, labelY: y + 4 });
  }
  const laidEdges = [];
  edges.forEach((edge, index) => {
    const from = positions.get(edge.from);
    const to = positions.get(edge.to);
    if (from === undefined || to === undefined) {
      return;
    }
    laidEdges.push({
      index: index,
      from: edge.from,
      to: edge.to,
      x1: from.x,
      y1: from.y,
      x2: to.x,
      y2: to.y,
      class: edgeClass(edge.kind),
    });
  });
  const tallest = Math.max(1, ...counts);
  return { width: 1100, height: 60 + 40 * tallest, nodes: laidNodes, edges: laidEdges };
}

export function filterGraph(nodes, edges, query) {
  const needle = query.toLowerCase();
  const hiddenNodes = Object.create(null);
  for (const node of nodes) {
    hiddenNodes[node.id] = !node.id.toLowerCase().includes(needle);
  }
  const hiddenEdges = edges.map(
    (edge) => !(hiddenNodes[edge.from] === false && hiddenNodes[edge.to] === false)
  );
  return { hiddenNodes: hiddenNodes, hiddenEdges: hiddenEdges };
}

export function init(document) {
  const nodeItems = Array.from(document.querySelectorAll("#nodes .node"));
  const edgeItems = Array.from(document.querySelectorAll("#edges .edge"));
  const nodes = nodeItems.map((item) => ({ id: item.dataset.id, type: item.dataset.type }));
  const edges = edgeItems.map((item) => ({
    from: item.dataset.from,
    to: item.dataset.to,
    kind: item.dataset.kind,
  }));
  const layout = layoutGraph(nodes, edges);
  const svg = document.querySelector("svg#dag");
  svg.setAttribute("width", layout.width);
  svg.setAttribute("height", layout.height);
  const lines = layout.edges.map((edge) => {
    const line = document.createElementNS(SVG_NS, "line");
    line.setAttribute("x1", edge.x1);
    line.setAttribute("y1", edge.y1);
    line.setAttribute("x2", edge.x2);
    line.setAttribute("y2", edge.y2);
    line.setAttribute("class", edge.class);
    svg.appendChild(line);
    return line;
  });
  const marks = layout.nodes.map((node, index) => {
    const link = document.createElementNS(SVG_NS, "a");
    link.setAttribute("href", nodeItems[index].querySelector("a").getAttribute("href"));
    const group = document.createElementNS(SVG_NS, "g");
    const circle = document.createElementNS(SVG_NS, "circle");
    circle.setAttribute("cx", node.x);
    circle.setAttribute("cy", node.y);
    circle.setAttribute("r", 8);
    const label = document.createElementNS(SVG_NS, "text");
    label.setAttribute("x", node.labelX);
    label.setAttribute("y", node.labelY);
    label.textContent = node.id;
    group.appendChild(circle);
    group.appendChild(label);
    link.appendChild(group);
    svg.appendChild(link);
    return group;
  });
  document.querySelector("#search").addEventListener("input", (event) => {
    const result = filterGraph(nodes, edges, event.target.value);
    nodeItems.forEach((item, index) => {
      item.classList.toggle("hidden", result.hiddenNodes[nodes[index].id]);
      marks[index].classList.toggle("hidden", result.hiddenNodes[nodes[index].id]);
    });
    edgeItems.forEach((item, index) => {
      item.classList.toggle("hidden", result.hiddenEdges[index]);
    });
    layout.edges.forEach((edge, index) => {
      lines[index].classList.toggle("hidden", result.hiddenEdges[edge.index]);
    });
  });
}
