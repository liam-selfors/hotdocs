export function hiddenByStatus(nodes, filter) {
  const result = {};
  for (const node of nodes) {
    result[node.id] = filter !== "all" && node.status !== filter;
  }
  return result;
}

export function init(document) {
  document.querySelectorAll("button[data-filter]").forEach((button) => {
    button.addEventListener("click", () => {
      const items = [...document.querySelectorAll("li.node")];
      const nodes = items.map((item) => ({
        id: item.dataset.nodeId,
        status: item.dataset.status,
      }));
      const hidden = hiddenByStatus(nodes, button.dataset.filter);
      items.forEach((item) => {
        item.hidden = hidden[item.dataset.nodeId];
        item.classList.toggle("hidden", hidden[item.dataset.nodeId]);
      });
    });
  });
}
