// Filters the provenance tracker page's nodes by status.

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
      const elements = Array.from(document.querySelectorAll("li.node"));
      const nodes = elements.map((element) => ({
        id: element.dataset.nodeId,
        status: element.dataset.status,
      }));
      const hidden = hiddenByStatus(nodes, button.dataset.filter);
      for (const element of elements) {
        element.hidden = hidden[element.dataset.nodeId];
        element.classList.toggle("hidden", hidden[element.dataset.nodeId]);
      }
    });
  }
}
