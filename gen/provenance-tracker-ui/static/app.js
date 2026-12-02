// Provenance tracker page script: filters node elements by status.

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
      const elements = Array.from(document.querySelectorAll("li.node"));
      const nodes = elements.map((element) => ({
        id: element.getAttribute("data-node-id"),
        status: element.getAttribute("data-status"),
      }));
      const hidden = hiddenByStatus(nodes, button.getAttribute("data-filter"));
      elements.forEach((element) => {
        element.hidden = hidden[element.getAttribute("data-node-id")];
        element.classList.toggle("hidden", hidden[element.getAttribute("data-node-id")]);
      });
    });
  });
}
