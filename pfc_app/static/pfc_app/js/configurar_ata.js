const formularioAta = document.getElementById("form-ata");
const opcoesAta = formularioAta.querySelectorAll("[data-ata-modo]");

function atualizarOpcoesAta() {
  const modo = formularioAta.elements.modo.value;
  for (const grupo of opcoesAta) {
    const ativo = grupo.dataset.ataModo === modo;
    const campo = grupo.querySelector("input, select");
    grupo.hidden = !ativo;
    campo.disabled = !ativo;
    campo.required = ativo;
  }
}

formularioAta.addEventListener("change", (event) => {
  if (event.target.name === "modo") {
    atualizarOpcoesAta();
  }
});
window.addEventListener("pageshow", atualizarOpcoesAta);
atualizarOpcoesAta();
