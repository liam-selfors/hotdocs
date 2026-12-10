export function hiddenByStatus(nodes, filter) {
  const result = {};
  for (const node of nodes) {
    result[node.id] = filter !== "all" && node.status !== filter;
  }
  return result;
}

export function init(document) {
  const buttons = document.querySelectorAll("button[data-filter]");
  for (const button of buttons) {
    button.addEventListener("click", () => {
      const elements = [...document.querySelectorAll("li.node")];
      const nodes = elements.map((el) => ({ id: el.dataset.nodeId, status: el.dataset.status }));
      const hidden = hiddenByStatus(nodes, button.dataset.filter);
      for (const el of elements) {
        el.hidden = hidden[el.dataset.nodeId];
        el.classList.toggle("hidden", hidden[el.dataset.nodeId]);
      }
    });
  }
}
