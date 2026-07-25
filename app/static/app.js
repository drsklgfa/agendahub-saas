const state = {
  accessToken: localStorage.getItem("agendahub.access"),
  refreshToken: localStorage.getItem("agendahub.refresh"),
  me: null,
  services: [],
  professionals: [],
  customers: [],
  appointments: [],
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const roleLabels = { owner: "Proprietário", admin: "Administrador", professional: "Profissional", customer: "Cliente" };
const statusLabels = { pending: "Pendente", confirmed: "Confirmado", completed: "Concluído", cancelled: "Cancelado", no_show: "Não compareceu" };
const publicState = {
  slug: null,
  tenant: null,
  accessToken: null,
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function showToast(message, error = false) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.className = `toast show${error ? " error" : ""}`;
  window.setTimeout(() => { toast.className = "toast"; }, 3600);
}

function formatMoney(cents) {
  return new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format((cents || 0) / 100);
}

function formatDateTime(value) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(new Date(value));
}

function localDateValue(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}


function setCurrentDateLabel() {
  const target = $("#current-date");
  if (!target) return;
  target.textContent = new Intl.DateTimeFormat("pt-BR", { weekday: "short", day: "2-digit", month: "short" }).format(new Date());
}

function renderDashboardInsights() {
  const chart = $("#weekly-chart");
  const breakdown = $("#status-breakdown");
  if (!chart || !breakdown) return;

  const now = new Date();
  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date(now);
    date.setHours(0, 0, 0, 0);
    date.setDate(date.getDate() + index);
    const next = new Date(date);
    next.setDate(next.getDate() + 1);
    const count = state.appointments.filter((item) => {
      const start = new Date(item.start_at);
      return start >= date && start < next && !["cancelled", "no_show"].includes(item.status);
    }).length;
    return { date, count };
  });
  const max = Math.max(1, ...days.map((item) => item.count));
  chart.innerHTML = days.map((item) => {
    const height = item.count ? Math.max(14, Math.round((item.count / max) * 100)) : 6;
    const label = new Intl.DateTimeFormat("pt-BR", { weekday: "short" }).format(item.date).replace(".", "");
    return `<div class="week-column"><strong>${item.count}</strong><div class="week-bar-track"><i class="week-bar" style="height:${height}%"></i></div><span>${escapeHtml(label)}</span></div>`;
  }).join("");

  const statusOrder = ["confirmed", "pending", "completed", "cancelled"];
  const total = Math.max(1, state.appointments.length);
  breakdown.innerHTML = statusOrder.map((status) => {
    const count = state.appointments.filter((item) => item.status === status).length;
    const width = Math.round((count / total) * 100);
    return `<div class="status-row"><span>${statusLabels[status]}</span><div class="status-track"><i class="status-fill ${status}" style="width:${width}%"></i></div><strong>${count}</strong></div>`;
  }).join("");
}

async function publicRequest(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (publicState.accessToken) headers.set("Authorization", `Bearer ${publicState.accessToken}`);
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) throw new Error(await parseError(response));
  if (response.status === 204) return null;
  return response.json();
}

function populatePublicProfessionals() {
  const serviceId = $("#public-service").value;
  const professionals = publicState.tenant.professionals.filter((professional) =>
    professional.services.some((service) => service.id === serviceId));
  $("#public-professional").innerHTML = '<option value="">Selecione</option>' + professionals
    .map((professional) => `<option value="${professional.id}">${escapeHtml(professional.full_name)}</option>`)
    .join("");
  $("#public-slot").innerHTML = '<option value="">Selecione serviço, profissional e data</option>';
}

async function loadPublicSlots() {
  const serviceId = $("#public-service").value;
  const professionalId = $("#public-professional").value;
  const date = $("#public-date").value;
  if (!serviceId || !professionalId || !date) return;
  try {
    const result = await publicRequest(`/api/public/${encodeURIComponent(publicState.slug)}/availability?professional_id=${encodeURIComponent(professionalId)}&service_id=${encodeURIComponent(serviceId)}&date=${encodeURIComponent(date)}`);
    $("#public-slot").innerHTML = result.slots.length
      ? '<option value="">Selecione</option>' + result.slots
        .map((slot) => `<option value="${slot.start_at}">${new Intl.DateTimeFormat("pt-BR", { timeStyle: "short" }).format(new Date(slot.start_at))}</option>`)
        .join("")
      : '<option value="">Sem horários disponíveis</option>';
  } catch (error) {
    showToast(error.message, true);
  }
}

function togglePublicAccountMode() {
  const existing = $("#public-existing-account").checked;
  $("#public-name-wrap").classList.toggle("hidden", existing);
  $("#public-name").required = !existing;
  $("#public-phone").disabled = existing;
}

async function submitPublicBooking(event) {
  event.preventDefault();
  const existing = $("#public-existing-account").checked;
  const email = $("#public-email").value;
  const password = $("#public-password").value;
  const submitButton = event.submitter;
  if (submitButton) submitButton.disabled = true;
  try {
    if (!existing) {
      await publicRequest(`/api/public/${encodeURIComponent(publicState.slug)}/customers`, {
        method: "POST",
        body: JSON.stringify({
          full_name: $("#public-name").value,
          email,
          password,
          phone: $("#public-phone").value || null,
        }),
      });
    }
    const tokens = await publicRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ tenant_slug: publicState.slug, email, password }),
    });
    publicState.accessToken = tokens.access_token;
    const appointment = await publicRequest("/api/appointments", {
      method: "POST",
      body: JSON.stringify({
        professional_id: $("#public-professional").value,
        service_id: $("#public-service").value,
        start_at: $("#public-slot").value,
        notes: $("#public-notes").value || null,
        idempotency_key: crypto.randomUUID(),
      }),
    });
    const success = $("#public-success");
    success.textContent = `Agendamento confirmado para ${formatDateTime(appointment.start_at)}. Status inicial: ${statusLabels[appointment.status] || appointment.status}.`;
    success.classList.remove("hidden");
    $("#public-notes").value = "";
    await loadPublicSlots();
    showToast("Agendamento realizado com sucesso.");
  } catch (error) {
    showToast(error.message, true);
  } finally {
    if (submitButton) submitButton.disabled = false;
  }
}

async function initPublicBooking(slug) {
  publicState.slug = slug;
  $("#login-view").classList.add("hidden");
  $("#app-view").classList.add("hidden");
  $("#public-booking-view").classList.remove("hidden");
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  $("#public-date").value = localDateValue(tomorrow);
  try {
    publicState.tenant = await publicRequest(`/api/public/${encodeURIComponent(slug)}`);
    $("#public-company-name").textContent = publicState.tenant.name;
    $("#public-company-timezone").textContent = `Horários exibidos para ${publicState.tenant.timezone}.`;
    $("#public-service").innerHTML = '<option value="">Selecione</option>' + publicState.tenant.services
      .map((service) => `<option value="${service.id}">${escapeHtml(service.name)} · ${formatMoney(service.price_cents)} · ${service.duration_minutes} min</option>`)
      .join("");
  } catch (error) {
    $("#public-company-name").textContent = "Empresa não encontrada";
    showToast(error.message, true);
  }
}

async function parseError(response) {
  try {
    const body = await response.json();
    if (body.errors?.length) {
      return `${body.detail} ${body.errors.map((item) => item.msg).join("; ")}`;
    }
    return body.detail || body.title || `Erro HTTP ${response.status}`;
  } catch {
    return `Erro HTTP ${response.status}`;
  }
}

async function refreshSession() {
  if (!state.refreshToken) return false;
  const response = await fetch("/api/auth/refresh", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: state.refreshToken }),
  });
  if (!response.ok) return false;
  const tokens = await response.json();
  saveTokens(tokens);
  return true;
}

async function api(path, options = {}, retry = true) {
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (state.accessToken) headers.set("Authorization", `Bearer ${state.accessToken}`);
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401 && retry && await refreshSession()) return api(path, options, false);
  if (!response.ok) throw new Error(await parseError(response));
  if (response.status === 204) return null;
  return response.json();
}

function saveTokens(tokens) {
  state.accessToken = tokens.access_token;
  state.refreshToken = tokens.refresh_token;
  localStorage.setItem("agendahub.access", state.accessToken);
  localStorage.setItem("agendahub.refresh", state.refreshToken);
}

function clearSession() {
  state.accessToken = null;
  state.refreshToken = null;
  state.me = null;
  localStorage.removeItem("agendahub.access");
  localStorage.removeItem("agendahub.refresh");
}

async function login(event) {
  event.preventDefault();
  try {
    const tokens = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        tenant_slug: $("#tenant-slug").value,
        email: $("#email").value,
        password: $("#password").value,
      }),
    }, false);
    saveTokens(tokens);
    await startApp();
    showToast("Login realizado com sucesso.");
  } catch (error) {
    showToast(error.message, true);
  }
}

async function logout() {
  try {
    if (state.refreshToken) await api("/api/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token: state.refreshToken }) });
  } catch {
    // Local logout remains valid even if the API is unavailable.
  }
  clearSession();
  $("#app-view").classList.add("hidden");
  $("#login-view").classList.remove("hidden");
}

function configureRoleUi() {
  const role = state.me.user.role;
  const staff = ["owner", "admin"].includes(role);
  const customer = role === "customer";
  $$('[data-view="services"], [data-view="professionals"], [data-view="customers"]').forEach((button) => {
    button.classList.toggle("hidden", !staff);
  });
  $("#appointment-customer-wrap").classList.toggle("hidden", customer);
  $("#appointment-customer").required = !customer;
}

async function startApp() {
  try {
    state.me = await api("/api/auth/me");
  } catch {
    clearSession();
    $("#login-view").classList.remove("hidden");
    $("#app-view").classList.add("hidden");
    return;
  }
  $("#tenant-name").textContent = state.me.tenant.name;
  $("#user-name").textContent = state.me.user.full_name;
  $("#user-role").textContent = roleLabels[state.me.user.role] || state.me.user.role;
  $("#public-page-link").href = `/agendar/${encodeURIComponent(state.me.tenant.slug)}`;
  $("#login-view").classList.add("hidden");
  $("#app-view").classList.remove("hidden");
  configureRoleUi();
  await refreshAll();
}

async function refreshAll() {
  try {
    await Promise.all([loadServices(), loadProfessionals(), loadCustomers(), loadAppointments(), loadDashboard()]);
    populateAppointmentSelectors();
    populateProfessionalServiceSelector();
    $("#connection-state").textContent = "API online";
  } catch (error) {
    $("#connection-state").textContent = "Falha de conexão";
    showToast(error.message, true);
  }
}

async function loadDashboard() {
  const role = state.me.user.role;
  if (["owner", "admin", "professional"].includes(role)) {
    const summary = await api("/api/dashboard/summary");
    const labels = [
      ["Serviços ativos", summary.total_services],
      ["Profissionais", summary.total_professionals],
      ["Clientes", summary.total_customers],
      ["Próximos", summary.upcoming_appointments],
    ];
    $("#summary-cards").innerHTML = labels.map(([label, value]) => `<article class="metric-card"><span>${escapeHtml(label)}</span><strong>${value}</strong></article>`).join("");
  } else {
    $("#summary-cards").innerHTML = `<article class="metric-card"><span>Meus agendamentos</span><strong>${state.appointments.length}</strong></article>`;
  }
  renderAppointmentTable($("#dashboard-appointments"), state.appointments.slice(0, 6), false);
  renderDashboardInsights();
}

async function loadServices() {
  state.services = await api("/api/services");
  $("#services-list").innerHTML = state.services.length ? state.services.map((service) => `
    <article class="list-card">
      <div><h4>${escapeHtml(service.name)}</h4><p>${escapeHtml(service.description || "Sem descrição")}</p><p>${service.duration_minutes} min + ${service.buffer_minutes} min de intervalo</p></div>
      <aside><strong>${formatMoney(service.price_cents)}</strong><p>Cancelamento: ${service.cancellation_window_hours}h</p></aside>
    </article>`).join("") : '<div class="empty">Nenhum serviço cadastrado.</div>';
}

async function loadProfessionals() {
  state.professionals = await api("/api/professionals");
  $("#professionals-list").innerHTML = state.professionals.length ? state.professionals.map((professional) => `
    <article class="list-card">
      <div><h4>${escapeHtml(professional.full_name)}</h4><p>${escapeHtml(professional.email)}</p><p>${escapeHtml(professional.bio || "Sem biografia")}</p></div>
      <aside><strong>${professional.services.length} serviço(s)</strong><p>${professional.working_hours.length} faixa(s) semanal(is)</p></aside>
    </article>`).join("") : '<div class="empty">Nenhum profissional cadastrado.</div>';
}

async function loadCustomers() {
  if (!["owner", "admin"].includes(state.me.user.role)) {
    state.customers = [];
    $("#customers-list").innerHTML = '<div class="empty">Disponível apenas para administração.</div>';
    return;
  }
  state.customers = await api("/api/users?role=customer&active=true");
  $("#customers-list").innerHTML = state.customers.length ? `
    <table><thead><tr><th>Nome</th><th>E-mail</th><th>Telefone</th><th>Criado em</th></tr></thead><tbody>
      ${state.customers.map((customer) => `<tr><td>${escapeHtml(customer.full_name)}</td><td>${escapeHtml(customer.email)}</td><td>${escapeHtml(customer.phone || "—")}</td><td>${formatDateTime(customer.created_at)}</td></tr>`).join("")}
    </tbody></table>` : '<div class="empty">Nenhum cliente cadastrado.</div>';
}

async function loadAppointments() {
  const filter = $("#appointment-status-filter")?.value;
  const suffix = filter ? `?status=${encodeURIComponent(filter)}` : "";
  const result = await api(`/api/appointments${suffix}`);
  state.appointments = result.items;
  renderAppointmentTable($("#appointments-list"), state.appointments, true);
}

function renderAppointmentTable(container, appointments, actions) {
  if (!appointments.length) {
    container.innerHTML = '<div class="empty">Nenhum agendamento encontrado.</div>';
    return;
  }
  container.innerHTML = `<table><thead><tr><th>Data</th><th>Cliente</th><th>Serviço</th><th>Profissional</th><th>Status</th>${actions ? "<th>Ações</th>" : ""}</tr></thead><tbody>
    ${appointments.map((item) => `<tr>
      <td>${formatDateTime(item.start_at)}</td>
      <td>${escapeHtml(item.customer_name)}</td>
      <td>${escapeHtml(item.service_name)}</td>
      <td>${escapeHtml(item.professional_name)}</td>
      <td><span class="badge ${item.status}">${statusLabels[item.status] || item.status}</span></td>
      ${actions ? `<td>${appointmentActions(item)}</td>` : ""}
    </tr>`).join("")}
  </tbody></table>`;
}

function appointmentActions(item) {
  const role = state.me.user.role;
  const buttons = [];
  if (["owner", "admin", "professional"].includes(role) && item.status === "pending") {
    buttons.push(`<button class="action-button" data-status-id="${item.id}" data-status="confirmed">Confirmar</button>`);
  }
  if (["owner", "admin", "professional"].includes(role) && item.status === "confirmed") {
    buttons.push(`<button class="action-button" data-status-id="${item.id}" data-status="completed">Concluir</button>`);
    buttons.push(`<button class="action-button" data-status-id="${item.id}" data-status="no_show">Ausência</button>`);
  }
  if (["pending", "confirmed"].includes(item.status)) {
    buttons.push(`<button class="action-button danger" data-cancel-id="${item.id}">Cancelar</button>`);
  }
  return buttons.join(" ") || "—";
}

function populateAppointmentSelectors() {
  const serviceSelect = $("#appointment-service");
  const selectedService = serviceSelect.value;
  serviceSelect.innerHTML = '<option value="">Selecione</option>' + state.services.map((service) => `<option value="${service.id}">${escapeHtml(service.name)}</option>`).join("");
  if (state.services.some((item) => item.id === selectedService)) serviceSelect.value = selectedService;
  populateProfessionalSelector();

  const customerSelect = $("#appointment-customer");
  customerSelect.innerHTML = '<option value="">Selecione</option>' + state.customers.map((customer) => `<option value="${customer.id}">${escapeHtml(customer.full_name)}</option>`).join("");
}

function populateProfessionalSelector() {
  const serviceId = $("#appointment-service").value;
  const options = serviceId ? state.professionals.filter((professional) => professional.services.some((service) => service.id === serviceId)) : state.professionals;
  $("#appointment-professional").innerHTML = '<option value="">Selecione</option>' + options.map((professional) => `<option value="${professional.id}">${escapeHtml(professional.full_name)}</option>`).join("");
  $("#appointment-slot").innerHTML = '<option value="">Selecione serviço, profissional e data</option>';
}

function populateProfessionalServiceSelector() {
  $("#professional-services").innerHTML = state.services.map((service) => `<option value="${service.id}">${escapeHtml(service.name)}</option>`).join("");
}

async function loadSlots() {
  const serviceId = $("#appointment-service").value;
  const professionalId = $("#appointment-professional").value;
  const date = $("#appointment-date").value;
  if (!serviceId || !professionalId || !date) return;
  try {
    const result = await api(`/api/appointments/availability?professional_id=${encodeURIComponent(professionalId)}&service_id=${encodeURIComponent(serviceId)}&date=${encodeURIComponent(date)}`);
    $("#appointment-slot").innerHTML = result.slots.length
      ? '<option value="">Selecione</option>' + result.slots.map((slot) => `<option value="${slot.start_at}">${new Intl.DateTimeFormat("pt-BR", { timeStyle: "short" }).format(new Date(slot.start_at))}</option>`).join("")
      : '<option value="">Sem horários disponíveis</option>';
  } catch (error) {
    showToast(error.message, true);
  }
}

async function createService(event) {
  event.preventDefault();
  try {
    await api("/api/services", {
      method: "POST",
      body: JSON.stringify({
        name: $("#service-name").value,
        description: $("#service-description").value || null,
        duration_minutes: Number($("#service-duration").value),
        buffer_minutes: Number($("#service-buffer").value),
        price_cents: Math.round(Number($("#service-price").value) * 100),
        cancellation_window_hours: Number($("#service-cancel-window").value),
      }),
    });
    event.target.reset();
    $("#service-duration").value = 60;
    $("#service-buffer").value = 0;
    $("#service-price").value = 0;
    $("#service-cancel-window").value = 24;
    await refreshAll();
    showToast("Serviço cadastrado.");
  } catch (error) {
    showToast(error.message, true);
  }
}

async function createProfessional(event) {
  event.preventDefault();
  const serviceIds = [...$("#professional-services").selectedOptions].map((option) => option.value);
  const workingHours = [];
  for (let day = 0; day < 5; day += 1) workingHours.push({ day_of_week: day, start_time: "08:00:00", end_time: "18:00:00" });
  try {
    await api("/api/professionals", {
      method: "POST",
      body: JSON.stringify({
        full_name: $("#professional-name").value,
        email: $("#professional-email").value,
        password: $("#professional-password").value,
        bio: $("#professional-bio").value || null,
        service_ids: serviceIds,
        working_hours: workingHours,
      }),
    });
    event.target.reset();
    $("#professional-password").value = "Prof@123";
    await refreshAll();
    showToast("Profissional cadastrado com agenda de segunda a sexta, das 8h às 18h.");
  } catch (error) {
    showToast(error.message, true);
  }
}

async function createAppointment(event) {
  event.preventDefault();
  const customerId = state.me.user.role === "customer" ? null : $("#appointment-customer").value;
  try {
    await api("/api/appointments", {
      method: "POST",
      body: JSON.stringify({
        professional_id: $("#appointment-professional").value,
        service_id: $("#appointment-service").value,
        start_at: $("#appointment-slot").value,
        customer_id: customerId || null,
        notes: $("#appointment-notes").value || null,
        idempotency_key: crypto.randomUUID(),
      }),
    });
    $("#appointment-notes").value = "";
    await refreshAll();
    await loadSlots();
    showToast("Agendamento criado com sucesso.");
  } catch (error) {
    showToast(error.message, true);
  }
}

async function handleAppointmentAction(event) {
  const statusButton = event.target.closest("[data-status-id]");
  const cancelButton = event.target.closest("[data-cancel-id]");
  try {
    if (statusButton) {
      await api(`/api/appointments/${statusButton.dataset.statusId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: statusButton.dataset.status }),
      });
      showToast("Status atualizado.");
    } else if (cancelButton) {
      const reason = window.prompt("Motivo do cancelamento (opcional):") || null;
      await api(`/api/appointments/${cancelButton.dataset.cancelId}/cancel`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
      showToast("Agendamento cancelado.");
    } else {
      return;
    }
    await refreshAll();
  } catch (error) {
    showToast(error.message, true);
  }
}

function switchView(viewName) {
  $$(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === viewName));
  $$(".view").forEach((view) => view.classList.toggle("active", view.id === `view-${viewName}`));
  const active = $(`.nav-item[data-view="${viewName}"]`);
  $("#page-title").textContent = active?.querySelector(".nav-label")?.textContent || "AgendaHub";
}

function setDefaultDate() {
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  $("#appointment-date").value = localDateValue(tomorrow);
}

$$("[data-demo-email]").forEach((button) => {
  button.addEventListener("click", () => {
    $$("[data-demo-email]").forEach((item) => item.classList.toggle("active", item === button));
    $("#tenant-slug").value = "clinica-demo";
    $("#email").value = button.dataset.demoEmail;
    $("#password").value = "Demo@123";
    showToast(`Perfil ${button.textContent.trim()} selecionado.`);
  });
});
setCurrentDateLabel();
$("#login-form").addEventListener("submit", login);
$("#logout-button").addEventListener("click", logout);
$("#refresh-button").addEventListener("click", refreshAll);
$("#service-form").addEventListener("submit", createService);
$("#professional-form").addEventListener("submit", createProfessional);
$("#appointment-form").addEventListener("submit", createAppointment);
$("#appointment-service").addEventListener("change", () => { populateProfessionalSelector(); loadSlots(); });
$("#appointment-professional").addEventListener("change", loadSlots);
$("#appointment-date").addEventListener("change", loadSlots);
$("#filter-appointments").addEventListener("click", loadAppointments);
$("#appointments-list").addEventListener("click", handleAppointmentAction);
$("#main-nav").addEventListener("click", (event) => {
  const button = event.target.closest("[data-view]");
  if (button && !button.classList.contains("hidden")) switchView(button.dataset.view);
});
$("#public-service").addEventListener("change", () => { populatePublicProfessionals(); loadPublicSlots(); });
$("#public-professional").addEventListener("change", loadPublicSlots);
$("#public-date").addEventListener("change", loadPublicSlots);
$("#public-existing-account").addEventListener("change", togglePublicAccountMode);
$("#public-booking-form").addEventListener("submit", submitPublicBooking);

const publicRoute = window.location.pathname.match(/^\/agendar\/([a-z0-9-]+)\/?$/);
if (publicRoute) {
  togglePublicAccountMode();
  initPublicBooking(publicRoute[1]);
} else {
  setDefaultDate();
  if (state.accessToken) startApp();
}
