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
    button.addEventListener("click", function () {
      const elements = Array.from(document.querySelectorAll("li.node"));
      const nodes = elements.map(function (element) {
        return {
          id: element.getAttribute("data-node-id"),
          status: element.getAttribute("data-status"),
        };
      });
      const hidden = hiddenByStatus(nodes, button.getAttribute("data-filter"));
      for (const element of elements) {
        const flag = hidden[element.getAttribute("data-node-id")];
        element.hidden = flag;
        element.classList.toggle("hidden", flag);
      }
    });
  }
}
