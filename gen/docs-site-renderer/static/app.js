// DAG view for the docs site: pure layout and filter functions, plus init.

export function layoutGraph(nodes, edges) {
  const columns = {"capability": 0, "component": 1, "var": 2};
  const counts = [0, 0, 0, 0];
  const byId = new Map();
  const laidNodes = [];
  for (const node of nodes) {
    const column = Object.hasOwn(columns, node.type) ? columns[node.type] : 3;
    const row = counts[column];
    counts[column] = row + 1;
    const x = 120 + 260 * column;
    const y = 30 + 40 * row;
    const laid = {"id": node.id, "x": x, "y": y, "labelX": x + 12, "labelY": y + 4};
    byId.set(node.id, laid);
    laidNodes.push(laid);
  }
  const classes = {"depends_on": "edge-depends-on", "realizes": "edge-realizes"};
  const laidEdges = [];
  edges.forEach((edge, index) => {
    if (byId.has(edge.from) && byId.has(edge.to)) {
      const start = byId.get(edge.from);
      const end = byId.get(edge.to);
      laidEdges.push({
        "index": index,
        "from": edge.from,
        "to": edge.to,
        "x1": start.x,
        "y1": start.y,
        "x2": end.x,
        "y2": end.y,
        "class": Object.hasOwn(classes, edge.kind) ? classes[edge.kind] : "edge-other",
      });
    }
  });
  const tallest = Math.max(1, ...counts);
  return {"width": 1100, "height": 60 + 40 * tallest, "nodes": laidNodes, "edges": laidEdges};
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
  return {"hiddenNodes": hiddenNodes, "hiddenEdges": hiddenEdges};
}

export function init(document) {
  const svgNs = "http://www.w3.org/2000/svg";
  const nodeItems = Array.from(document.querySelectorAll("#nodes .node"));
  const edgeItems = Array.from(document.querySelectorAll("#edges .edge"));
  const nodes = nodeItems.map((item) => ({"id": item.dataset.id, "type": item.dataset.type}));
  const edges = edgeItems.map((item) => ({
    "from": item.dataset.from,
    "to": item.dataset.to,
    "kind": item.dataset.kind,
  }));
  const layout = layoutGraph(nodes, edges);
  const svg = document.querySelector("svg#dag");
  svg.setAttribute("width", layout.width);
  svg.setAttribute("height", layout.height);

  const edgeMarks = layout.edges.map((laid) => {
    const line = document.createElementNS(svgNs, "line");
    line.setAttribute("x1", laid.x1);
    line.setAttribute("y1", laid.y1);
    line.setAttribute("x2", laid.x2);
    line.setAttribute("y2", laid.y2);
    line.setAttribute("class", laid.class);
    line.setAttribute("data-from", laid.from);
    line.setAttribute("data-to", laid.to);
    svg.appendChild(line);
    return {"index": laid.index, "mark": line};
  });

  const nodeMarks = layout.nodes.map((laid, index) => {
    const link = document.createElementNS(svgNs, "a");
    link.setAttribute("href", nodeItems[index].querySelector("a").getAttribute("href"));
    const group = document.createElementNS(svgNs, "g");
    group.setAttribute("data-id", laid.id);
    const circle = document.createElementNS(svgNs, "circle");
    circle.setAttribute("cx", laid.x);
    circle.setAttribute("cy", laid.y);
    circle.setAttribute("r", 8);
    const label = document.createElementNS(svgNs, "text");
    label.setAttribute("x", laid.labelX);
    label.setAttribute("y", laid.labelY);
    label.textContent = laid.id;
    group.appendChild(circle);
    group.appendChild(label);
    link.appendChild(group);
    svg.appendChild(link);
    return group;
  });

  const search = document.querySelector("#search");
  search.addEventListener("input", () => {
    const result = filterGraph(nodes, edges, search.value);
    nodeItems.forEach((item, index) => {
      const hidden = result.hiddenNodes[nodes[index].id];
      item.classList.toggle("hidden", hidden);
      nodeMarks[index].classList.toggle("hidden", hidden);
    });
    edgeItems.forEach((item, index) => {
      item.classList.toggle("hidden", result.hiddenEdges[index]);
    });
    edgeMarks.forEach((entry) => {
      entry.mark.classList.toggle("hidden", result.hiddenEdges[entry.index]);
    });
  });
}
