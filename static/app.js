// RevPilot - Clean & Simple AI Revenue Recovery Client

let paymentsData = [];
let analyticsData = null;
let currentSelectedPayment = null;
let chartStatusInstance = null;
let chartReasonsInstance = null;

document.addEventListener("DOMContentLoaded", () => {
  initApp();
  // Auto-refresh analytics & table every 15 seconds
  setInterval(() => {
    loadAnalytics();
    loadPayments(false);
  }, 15000);
});

async function initApp() {
  lucide.createIcons();
  await loadAnalytics();
  await loadPayments();
}

// Utility: Format currency in INR
function formatINR(val) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0
  }).format(val || 0);
}

// ==========================================
// DATA FETCHING & KPI UPDATES
// ==========================================

async function loadAnalytics() {
  try {
    const res = await fetch("/api/analytics/summary");
    if (!res.ok) throw new Error("Failed to fetch analytics");
    analyticsData = await res.json();

    // Update KPI Cards
    document.getElementById("kpiTotalFailed").textContent = formatINR(analyticsData.total_failed_amount);
    document.getElementById("kpiFailedCount").textContent = analyticsData.total_failed_payments;

    document.getElementById("kpiPotentialRecovery").textContent = formatINR(analyticsData.potential_recovery_amount);
    document.getElementById("kpiActiveCount").textContent = analyticsData.active_recovery_count;

    document.getElementById("kpiRecoveredRevenue").textContent = formatINR(analyticsData.recovered_amount);

    document.getElementById("kpiRecoveryRate").textContent = `${analyticsData.recovery_rate_percentage}%`;
    document.getElementById("kpiSavedFees").textContent = formatINR(analyticsData.saved_gateway_fees);
    document.getElementById("kpiStoppedCountBadge").textContent = `${analyticsData.stopped_recovery_count} Stopped`;

    renderCharts(analyticsData);
  } catch (err) {
    console.error("Error loading analytics:", err);
  }
}

async function loadPayments(showFeedback = true) {
  try {
    const searchVal = document.getElementById("tableSearch")?.value || "";
    const activePill = document.querySelector(".status-pill.active");
    const statusVal = activePill ? activePill.dataset.status : "";
    const scoreVal = document.getElementById("filterScore")?.value || "";

    const params = new URLSearchParams();
    if (searchVal) params.append("search", searchVal);
    if (statusVal) params.append("status", statusVal);
    if (scoreVal) params.append("score_tier", scoreVal);

    const res = await fetch(`/api/payments?${params.toString()}`);
    if (!res.ok) throw new Error("Failed to fetch payments");
    paymentsData = await res.json();

    renderTable(paymentsData);
  } catch (err) {
    console.error("Error loading payments:", err);
    if (showFeedback) showToast("Error loading payments data", "error");
  }
}

function filterTable() {
  loadPayments(false);
}

function setStatusFilter(status) {
  document.querySelectorAll(".status-pill").forEach(p => p.classList.remove("active"));
  const target = document.querySelector(`.status-pill[data-status="${status}"]`);
  if (target) target.classList.add("active");
  loadPayments(false);
}

// ==========================================
// TABLE RENDERING
// ==========================================

function renderTable(payments) {
  const tbody = document.getElementById("paymentsTableBody");
  if (!payments || payments.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" class="text-center py-10 text-gray-400">
          <div class="flex flex-col items-center justify-center space-y-2">
            <i data-lucide="inbox" class="w-8 h-8 text-gray-500"></i>
            <span class="text-xs">No payment cases found.</span>
          </div>
        </td>
      </tr>
    `;
    lucide.createIcons();
    return;
  }

  tbody.innerHTML = payments.map(p => {
    // Score Badge Class
    let scoreClass = "score-badge-low";
    if (p.recovery_score >= 70) scoreClass = "score-badge-high";
    else if (p.recovery_score >= 40) scoreClass = "score-badge-med";

    // Status Badge Style
    let statusBadge = `<span class="status-tag status-pending">${p.status}</span>`;
    if (p.status === "RECOVERED") {
      statusBadge = `<span class="status-tag status-recovered"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>Recovered</span>`;
    } else if (p.status === "RECOVERY_STOPPED") {
      statusBadge = `<span class="status-tag status-stopped">Stopped</span>`;
    } else if (p.status === "RETRY_SCHEDULED") {
      statusBadge = `<span class="status-tag status-amber">Retry Scheduled</span>`;
    } else if (p.status === "UPDATE_REQUESTED") {
      statusBadge = `<span class="status-tag status-pending">Update Sent</span>`;
    } else if (p.status === "REMINDER_SENT") {
      statusBadge = `<span class="status-tag status-pending">Reminder Sent</span>`;
    }

    // Recommendation Badge
    let recBadge = `<span class="action-tag text-emerald-300 font-bold">${p.recommended_action}</span>`;
    if (p.recommended_action === "STOP_RECOVERY") {
      recBadge = `<span class="action-tag text-rose-300 font-bold">STOP_RECOVERY</span>`;
    } else if (p.recommended_action === "UPDATE_PAYMENT_METHOD") {
      recBadge = `<span class="action-tag text-amber-300 font-bold">UPDATE_CARD</span>`;
    }

    // Customer Initials
    const initials = (p.customer_name || "CU").split(" ").map(n => n[0]).join("").toUpperCase().slice(0, 2);
    const prevWins = p.customer?.previous_successful_payments ?? 0;
    const prevFails = p.customer?.previous_failures ?? 0;
    const reasonClean = p.failure_reason.replace(/_/g, " ");
    const isTerminal = ["RECOVERED", "RECOVERY_STOPPED", "FAILED_PERMANENTLY"].includes(p.status);

    return `
      <tr class="hover:bg-[#162032] transition-colors">
        <td class="px-4 py-3 font-mono font-medium text-gray-300 text-xs">
          ${p.id}
        </td>

        <td class="px-4 py-3">
          <div class="flex items-center space-x-2.5">
            <div class="w-7 h-7 rounded-lg bg-[#1F2937] text-gray-200 border border-[#374151] flex items-center justify-center font-bold text-[11px]">
              ${initials}
            </div>
            <div>
              <div class="font-semibold text-white text-xs">${p.customer_name || 'Anonymous'}</div>
              <div class="text-[10px] text-gray-400">
                ${prevWins} wins, ${prevFails} fails
              </div>
            </div>
          </div>
        </td>

        <td class="px-4 py-3 font-bold text-white font-mono text-xs">
          ${formatINR(p.amount)}
        </td>

        <td class="px-4 py-3">
          <span class="px-2 py-0.5 rounded bg-[#1F2937] border border-[#374151] text-gray-300 text-[11px] capitalize">
            ${reasonClean}
          </span>
        </td>

        <td class="px-4 py-3">
          <span class="${scoreClass}">
            ${p.recovery_score}/100
          </span>
        </td>

        <td class="px-4 py-3">
          ${recBadge}
        </td>

        <td class="px-4 py-3">
          ${statusBadge}
        </td>

        <td class="px-4 py-3 text-right space-x-1.5">
          ${!isTerminal ? `
            <button onclick="executeQuickAction('${p.id}')" title="Execute AI Recommended Action" class="px-2.5 py-1 rounded bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500 hover:text-emerald-950 border border-emerald-500/30 text-xs font-bold transition-all">
              Execute
            </button>
          ` : ''}
          <button onclick="openDetailsModal('${p.id}')" title="View Case Details" class="px-2.5 py-1 rounded bg-[#1F2937] text-gray-300 hover:bg-[#374151] hover:text-white border border-[#374151] text-xs transition-all">
            Details
          </button>
        </td>
      </tr>
    `;
  }).join("");

  lucide.createIcons();
}

// ==========================================
// CHARTS (Chart.js)
// ==========================================

function renderCharts(data) {
  // 1. Status Chart
  const ctxStatus = document.getElementById("chartStatus")?.getContext("2d");
  if (ctxStatus) {
    const statusLabels = (data.status_distribution || []).map(s => s.status);
    const statusCounts = (data.status_distribution || []).map(s => s.count);

    if (chartStatusInstance) chartStatusInstance.destroy();

    chartStatusInstance = new Chart(ctxStatus, {
      type: "doughnut",
      data: {
        labels: statusLabels,
        datasets: [{
          data: statusCounts,
          backgroundColor: ["#10B981", "#6366F1", "#F59E0B", "#3B82F6", "#8B5CF6", "#EF4444"],
          borderColor: "#111827",
          borderWidth: 2
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: { boxWidth: 10, padding: 10, color: "#9CA3AF", font: { size: 10, family: "Inter" } }
          }
        },
        cutout: "70%"
      }
    });
  }

  // 2. Reasons Chart
  const ctxReasons = document.getElementById("chartReasons")?.getContext("2d");
  if (ctxReasons) {
    const reasons = data.failure_reason_breakdown || [];
    const labels = reasons.map(r => r.reason);
    const totalAmounts = reasons.map(r => r.total_amount);
    const recoveredAmounts = reasons.map(r => r.recovered_amount);

    if (chartReasonsInstance) chartReasonsInstance.destroy();

    chartReasonsInstance = new Chart(ctxReasons, {
      type: "bar",
      data: {
        labels: labels,
        datasets: [
          {
            label: "Recovered (₹)",
            data: recoveredAmounts,
            backgroundColor: "#10B981",
            borderRadius: 4
          },
          {
            label: "Failed (₹)",
            data: totalAmounts,
            backgroundColor: "#374151",
            borderRadius: 4
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { grid: { display: false }, ticks: { color: "#9CA3AF", font: { size: 10, family: "Inter" } } },
          y: {
            grid: { color: "rgba(55, 65, 81, 0.4)" },
            ticks: {
              color: "#9CA3AF",
              font: { size: 10, family: "Inter" },
              callback: val => "₹" + (val >= 1000 ? (val/1000).toFixed(0) + "k" : val)
            }
          }
        },
        plugins: {
          legend: { position: "top", labels: { boxWidth: 10, color: "#D1D5DB", font: { size: 11, family: "Inter" } } }
        }
      }
    });
  }
}

// ==========================================
// ACTIONS & MODALS
// ==========================================

async function runBatchRecovery() {
  const btn = document.getElementById("btnAutoRecover");
  const orig = btn.innerHTML;
  btn.innerHTML = `<i data-lucide="loader-2" class="w-4 h-4 animate-spin"></i><span>Processing...</span>`;
  lucide.createIcons();

  try {
    const res = await fetch("/api/payments/batch-recover", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ min_score: 25, force_all_pending: true })
    });
    if (!res.ok) throw new Error("Batch recovery failed");
    const result = await res.json();

    showToast(`⚡ AI Agent processed ${result.total_processed} payment cases!`, "success");
    await loadAnalytics();
    await loadPayments(false);
  } catch (err) {
    console.error(err);
    showToast("Batch recovery failed", "error");
  } finally {
    btn.innerHTML = orig;
    lucide.createIcons();
  }
}

async function executeQuickAction(paymentId) {
  try {
    const res = await fetch(`/api/payments/${paymentId}/execute`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ execution_type: "AI_AUTONOMOUS" })
    });
    if (!res.ok) throw new Error("Action failed");
    const data = await res.json();

    showToast(`Action: ${data.action_taken} (${data.current_status})`, "success");
    await loadAnalytics();
    await loadPayments(false);
  } catch (err) {
    console.error(err);
    showToast("Failed executing action", "error");
  }
}

async function advanceAllSimulations() {
  try {
    const res = await fetch("/api/simulation/advance-all-outcomes", { method: "POST" });
    if (!res.ok) throw new Error("Advance failed");
    const data = await res.json();

    showToast(`🎲 Advanced outcomes for ${data.processed_count} cases!`, "info");
    await loadAnalytics();
    await loadPayments(false);
  } catch (err) {
    console.error(err);
    showToast("Error advancing simulations", "error");
  }
}

async function resetDataset() {
  if (!confirm("Reset database to default sample dataset?")) return;
  try {
    const res = await fetch("/api/simulation/seed", { method: "POST" });
    if (!res.ok) throw new Error("Reset failed");
    showToast("🔄 Dataset reset successfully!", "success");
    await loadAnalytics();
    await loadPayments(false);
  } catch (err) {
    console.error(err);
    showToast("Reset failed", "error");
  }
}

// ==========================================
// CASE DETAILS MODAL
// ==========================================

async function openDetailsModal(paymentId) {
  try {
    const res = await fetch(`/api/payments/${paymentId}`);
    if (!res.ok) throw new Error("Payment not found");
    const p = await res.json();
    currentSelectedPayment = p;

    document.getElementById("modalDetailTitle").textContent = `Case: ${p.customer_name || 'Customer'}`;
    document.getElementById("modalDetailSubtitle").textContent = `${p.id} • ${p.status}`;
    document.getElementById("modalScoreVal").textContent = `${p.recovery_score}/100`;
    document.getElementById("modalActionBadge").textContent = p.recommended_action;
    document.getElementById("modalAiReasoning").textContent = p.ai_reasoning || "AI analysis complete.";

    document.getElementById("modalCustName").textContent = p.customer_name || "N/A";
    document.getElementById("modalAmount").textContent = formatINR(p.amount);
    
    const prevWins = p.customer?.previous_successful_payments ?? 0;
    const prevFails = p.customer?.previous_failures ?? 0;
    document.getElementById("modalCustHistory").textContent = `${prevWins} wins, ${prevFails} fails`;
    document.getElementById("modalFailureCode").textContent = p.failure_code || p.failure_reason;

    const logs = p.logs || [];
    const commLog = logs.find(l => l.communication_content);
    document.getElementById("modalCommPreview").textContent = commLog ? commLog.communication_content : "AI communication will generate upon executing reminder or card update.";

    const logsContainer = document.getElementById("modalAuditLogs");
    if (logs.length === 0) {
      logsContainer.innerHTML = `<div class="text-xs text-gray-500">No logs yet.</div>`;
    } else {
      logsContainer.innerHTML = logs.map(l => `
        <div class="p-2 rounded bg-[#0B0F17] border border-[#1F2937] text-[11px]">
          <div class="flex justify-between font-mono text-gray-400">
            <span><strong>${l.action_taken}</strong></span>
            <span>${new Date(l.created_at).toLocaleTimeString()}</span>
          </div>
          <p class="text-gray-300 mt-0.5">${l.notes || ''}</p>
        </div>
      `).join("");
    }

    document.getElementById("modalDetails").classList.remove("hidden");
    lucide.createIcons();
  } catch (err) {
    console.error(err);
    showToast("Failed loading details", "error");
  }
}

function closeDetailsModal() {
  document.getElementById("modalDetails").classList.add("hidden");
  currentSelectedPayment = null;
}

async function executeModalAction() {
  if (!currentSelectedPayment) return;
  await executeQuickAction(currentSelectedPayment.id);
  await openDetailsModal(currentSelectedPayment.id);
}

function copyCommText() {
  const text = document.getElementById("modalCommPreview")?.textContent;
  if (text) {
    navigator.clipboard.writeText(text);
    showToast("📋 Copied to clipboard!", "success");
  }
}

// ==========================================
// WEBHOOK MODAL & PRESETS
// ==========================================

function openWebhookModal() {
  const rand = Math.floor(100 + Math.random() * 900);
  document.getElementById("whPaymentId").value = `PAY${rand}`;
  document.getElementById("modalWebhook").classList.remove("hidden");
  lucide.createIcons();
}

function closeWebhookModal() {
  document.getElementById("modalWebhook").classList.add("hidden");
}

function fillPreset(customer, amount, reason, success, fail) {
  document.getElementById("whCustomer").value = customer;
  document.getElementById("whAmount").value = amount;
  document.getElementById("whFailureReason").value = reason;
  document.getElementById("whPrevSuccess").value = success;
  document.getElementById("whPrevFail").value = fail;
}

function triggerPresetCase(customer, amount, reason, success, fail) {
  openWebhookModal();
  fillPreset(customer, amount, reason, success, fail);
}

async function submitWebhook(e) {
  e.preventDefault();
  const payload = {
    payment_id: document.getElementById("whPaymentId").value.trim(),
    customer: document.getElementById("whCustomer").value.trim(),
    amount: parseFloat(document.getElementById("whAmount").value),
    failure_reason: document.getElementById("whFailureReason").value,
    previous_successful_payments: parseInt(document.getElementById("whPrevSuccess").value) || 0,
    previous_failures: parseInt(document.getElementById("whPrevFail").value) || 0
  };

  try {
    const res = await fetch("/api/simulation/webhook", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Webhook failed");
    }
    const data = await res.json();

    closeWebhookModal();
    showToast(`✅ Payment ${data.id} ingested (Score: ${data.recovery_score}/100)`, "success");
    await loadAnalytics();
    await loadPayments(false);
  } catch (err) {
    console.error(err);
    showToast(err.message || "Failed submitting webhook", "error");
  }
}

// ==========================================
// TOAST
// ==========================================

function showToast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  const toast = document.createElement("div");
  toast.className = "toast-clean";

  let icon = "info";
  if (type === "success") icon = "check-circle";
  else if (type === "error") icon = "alert-circle";

  toast.innerHTML = `
    <i data-lucide="${icon}" class="w-4 h-4 text-emerald-400"></i>
    <span>${message}</span>
  `;

  container.appendChild(toast);
  lucide.createIcons();

  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transition = "all 0.2s ease";
    setTimeout(() => toast.remove(), 200);
  }, 3500);
}
