document.querySelectorAll("form.investigation").forEach(form => {
  form.addEventListener("submit", () => {
    const button = form.querySelector("button");
    button.disabled = true;
    button.textContent = "Investigando, aguarde...";
  });
});
document.querySelectorAll("textarea[name=motivo]").forEach(field => {
  field.addEventListener("input", () => field.setCustomValidity(field.value.trim() ? "" : "Informe uma justificativa."));
});
