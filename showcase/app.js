const demoAppointments = [
  ["29/07 · 09:00", "Cliente Demo", "Consulta inicial", "Dra. Marina Costa", "Confirmado"],
  ["29/07 · 10:30", "Ana Silva", "Avaliação express", "Dr. Rafael Martins", "Confirmado"],
  ["29/07 · 14:00", "Bruno Lima", "Retorno", "Dra. Marina Costa", "Pendente"],
  ["30/07 · 09:30", "Camila Rocha", "Teleatendimento", "Dr. Rafael Martins", "Confirmado"],
  ["30/07 · 13:30", "Diego Alves", "Consulta inicial", "Dra. Marina Costa", "Pendente"],
];
const services = [
  ["Consulta inicial", "Avaliação completa e plano de atendimento.", "60 min", "R$ 150,00"],
  ["Retorno", "Acompanhamento e ajustes do atendimento.", "30 min", "R$ 80,00"],
  ["Avaliação express", "Atendimento objetivo para demandas pontuais.", "45 min", "R$ 120,00"],
  ["Teleatendimento", "Consulta remota com confirmação imediata.", "40 min", "R$ 100,00"],
];
const team = [
  ["MC", "Dra. Marina Costa", "Avaliações e acompanhamento continuado", "2 serviços"],
  ["RM", "Dr. Rafael Martins", "Atendimentos presenciais e remotos", "3 serviços"],
];
const titles = { overview: "Visão geral", appointments: "Agendamentos", services: "Serviços", team: "Profissionais" };
const toast = document.querySelector("#demo-toast");
function showToast(message) { toast.textContent = message; toast.className = "show"; window.setTimeout(() => { toast.className = ""; }, 2600); }
function renderData() {
  document.querySelector("#appointment-rows").innerHTML = demoAppointments.map((item) => `<tr><td>${item[0]}</td><td>${item[1]}</td><td>${item[2]}</td><td>${item[3]}</td><td><span class="status ${item[4] === "Pendente" ? "pending" : ""}">${item[4]}</span></td></tr>`).join("");
  document.querySelector("#service-cards").innerHTML = services.map((item, index) => `<article><div class="card-top"><span class="card-icon">${String(index + 1).padStart(2, "0")}</span><span class="price">${item[3]}</span></div><h4>${item[0]}</h4><p>${item[1]}</p><small>${item[2]} · ativo</small></article>`).join("");
  document.querySelector("#team-cards").innerHTML = team.map((item) => `<article><div class="card-top"><span class="card-icon">${item[0]}</span><span class="status">Ativo</span></div><h4>${item[1]}</h4><p>${item[2]}</p><small>${item[3]} · segunda a sexta</small></article>`).join("");
}
document.querySelector("#demo-nav").addEventListener("click", (event) => {
  const button = event.target.closest("[data-demo-view]"); if (!button) return;
  document.querySelectorAll("[data-demo-view]").forEach((item) => item.classList.toggle("active", item === button));
  document.querySelectorAll(".demo-view").forEach((view) => view.classList.toggle("active", view.id === `demo-view-${button.dataset.demoView}`));
  document.querySelector("#demo-title").textContent = titles[button.dataset.demoView];
});
document.querySelector("#demo-refresh").addEventListener("click", () => showToast("Dados demonstrativos atualizados."));
document.querySelector("#new-booking").addEventListener("click", () => showToast("Na aplicação real, este botão abre o fluxo de agendamento."));
renderData();
