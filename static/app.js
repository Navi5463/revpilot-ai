// RevPilot — Complete Client Application
// Handles views, live metrics, payment table, AI execution, simulation, audit logs & customer directory

let paymentsData = [];
let analyticsData = null;
let customersData = [];
let logsData = [];
let currentSelectedPayment = null;
let currentView = "queue";
let chartStatusInstance = null;
let chartReasonsInstance = null;

// Initialize on DOM load
document.addEventListener("DOMContentLoaded", () => {
  initApp();
  
  // Auto-refresh data every 15 seconds in background
  setInterval(() => {
    if (currentView === "queue") {
      loadPayments(false);
      loadAnalytics(false);
    } else if (currentView === "analytics") {
      loadAnalytics(false);
    } else if (currentView === "customers") {
      loadCustomers(false);
    } else if (currentView === "logs") {
      loadLogs(false);
    }
  }, 15000);
});

async function initApp() {
  // Initialize saved theme
  const savedTheme = localStorage.getItem("revpilot-theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);
  updateThemeIcon(savedTheme);

  // Initialize Lucide icons
  lucide.createIcons();

  // Load initial data
  await loadAnalytics(false);
  await loadPayments(false);
  await loadCustomerCount();
}

// Utility: Format currency in Indian Rupees (INR)
function formatINR(val) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0
  }).format(val || 0);
}

// =========================================================
// 1. THEME SWITCHER (Light / Dark)
// =========================================================

function toggleTheme() {
  const currentTheme = document.documentElement.getAttribute("data-theme") || "light";
  const newTheme = currentTheme === "dark" ? "light" : "dark";
  
  document.documentElement.setAttribute("data-theme", newTheme);
  localStorage.setItem("revpilot-theme", newTheme);
  updateThemeIcon(newTheme);

  // Re-render charts with updated theme colors if on analytics view
  if (analyticsData) {
    renderCharts(analyticsData);
  }
}

function updateThemeIcon(theme) {
  const icon = document.getElementById("themeIcon");
  if (icon) {
    icon.setAttribute("data-lucide", theme === "dark" ? "sun" : "moon");
    lucide.createIcons();
  }
}

// =========================================================
// 2. VIEW SWITCHER (Tabs Navigation)
// =========================================================

function switchView(viewName) {
  currentView = viewName;

  // View containers
  const views = {
    queue: document.getElementById("viewQueue"),
    analytics: document.getElementById("viewAnalytics"),
    customers: document.getElementById("viewCustomers"),
    logs: document.getElementById("viewLogs")
  };

  // Nav items
  const navItems = {
    queue: document.getElementById("tabNavQueue"),
    analytics: document.getElementById("tabNavAnalytics"),
    customers: document.getElementById("tabNavCustomers"),
    logs: document.getElementById("tabNavLogs")
  };

  // Breadcrumb Titles
  const titles = {
    queue: "Payment Recovery Queue",
    analytics: "Revenue Recovery Analytics",
    customers: "Customer Trust Directory",
    logs: "AI Action Audit Trail"
  };

  // Update panels visibility
  Object.keys(views).forEach(k => {
    if (views[k]) {
      if (k === viewName) {
        views[k].classList.remove("hidden");
      } else {
        views[k].classList.add("hidden");
      }
    }
  });

  // Update sidebar active classes
  Object.keys(navItems).forEach(k => {
    if (navItems[k]) {
      if (k === viewName) {
        navItems[k].classList.add("active");
      } else {
        navItems[k].classList.remove("active");
      }
    }
  });

  // Update breadcrumb
  const breadcrumb = document.getElementById("breadcrumbTitle");
  if (breadcrumb) {
    breadcrumb.textContent = titles[viewName] || "Dashboard";
  }

  // Load data for active view
  if (viewName === "queue") {
    loadPayments(false);
  } else if (viewName === "analytics") {
    loadAnalytics(true);
  } else if (viewName === "customers") {
    loadCustomers(true);
  } else if (viewName === "logs") {
    loadLogs(true);
  }

  lucide.createIcons();
}

// =========================================================
// 3. ANALYTICS & KPI METRICS
// =========================================================

async function loadAnalytics(reRender = true) {
  try {
    const res = await fetch("/api/analytics/summary");
    if (!res.ok) throw new Error("Failed to fetch analytics summary");
    analyticsData = await res.json();

    // Top 4 KPI Cards
    const elTotal = document.getElementById("kpiTotalFailed");
    if (elTotal) elTotal.textContent = formatINR(analyticsData.total_failed_amount);

    const elFailedCount = document.getElementById("kpiFailedCount");
    if (elFailedCount) elFailedCount.textContent = analyticsData.total_failed_payments;

    const elPotential = document.getElementById("kpiPotentialRecovery");
    if (elPotential) elPotential.textContent = formatINR(analyticsData.potential_recovery_amount);

    const elActiveCount = document.getElementById("kpiActiveCount");
    if (elActiveCount) elActiveCount.textContent = analyticsData.active_recovery_count;

    const elRecovered = document.getElementById("kpiRecoveredRevenue");
    if (elRecovered) elRecovered.textContent = formatINR(analyticsData.recovered_amount);

    const elRate = document.getElementById("kpiRecoveryRate");
    if (elRate) elRate.textContent = `${analyticsData.recovery_rate_percentage}%`;

    const elSaved = document.getElementById("kpiSavedFees");
    if (elSaved) elSaved.textContent = formatINR(analyticsData.saved_gateway_fees);

    const elStoppedBadge = document.getElementById("kpiStoppedCountBadge");
    if (elStoppedBadge) elStoppedBadge.textContent = `${analyticsData.stopped_recovery_count} Stopped`;

    // Analytics Tab Score Tier breakdown cards
    if (analyticsData.score_tier_breakdown && analyticsData.score_tier_breakdown.length >= 3) {
      const highTier = analyticsData.score_tier_breakdown[0];
      const medTier = analyticsData.score_tier_breakdown[1];
      const lowTier = analyticsData.score_tier_breakdown[2];

      const elHCount = document.getElementById("statHighTierCount");
      if (elHCount) elHCount.textContent = `${highTier.count} Cases`;
      const elHAmount = document.getElementById("statHighTierAmount");
      if (elHAmount) elHAmount.textContent = `${formatINR(highTier.amount)} value`;

      const elMCount = document.getElementById("statMedTierCount");
      if (elMCount) elMCount.textContent = `${medTier.count} Cases`;
      const elMAmount = document.getElementById("statMedTierAmount");
      if (elMAmount) elMAmount.textContent = `${formatINR(medTier.amount)} value`;

      const elLCount = document.getElementById("statLowTierCount");
      if (elLCount) elLCount.textContent = `${lowTier.count} Cases`;
      const elLAmount = document.getElementById("statLowTierAmount");
      if (elLAmount) elLAmount.textContent = `${formatINR(lowTier.amount)} value`;
    }

    if (reRender) {
      renderCharts(analyticsData);
    }
  } catch (err) {
    console.error("Error loading analytics:", err);
  }
}

// =========================================================
// 4. CHART RENDERING (Chart.js)
// =========================================================

function renderCharts(data) {
  if (!data) return;
  const isDark = document.documentElement.getAttribute("data-theme") === "dark";
  const textColor = isDark ? "#94A3B8" : "#64748B";
  const gridColor = isDark ? "rgba(55, 65, 81, 0.4)" : "rgba(226, 232, 240, 0.8)";
  const bgCard = isDark ? "#111827" : "#FFFFFF";

  // 1. Status Doughnut Chart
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
          backgroundColor: [
            "#10B981", "#6366F1", "#F59E0B", "#3B82F6", "#8B5CF6", "#EF4444", "#EC4899"
          ],
          borderColor: bgCard,
          borderWidth: 3
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              boxWidth: 10,
              padding: 10,
              color: textColor,
              font: { size: 10, family: "Plus Jakarta Sans" }
            }
          }
        },
        cutout: "70%"
      }
    });
  }

  // 2. Reasons Bar Chart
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
            label: "Recovered Revenue",
            data: recoveredAmounts,
            backgroundColor: "#10B981",
            borderRadius: 6
          },
          {
            label: "Failed Revenue",
            data: totalAmounts,
            backgroundColor: isDark ? "#374151" : "#CBD5E1",
            borderRadius: 6
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: textColor, font: { size: 10, family: "Plus Jakarta Sans" } }
          },
          y: {
            grid: { color: gridColor },
            ticks: {
              color: textColor,
              font: { size: 10, family: "JetBrains Mono" },
              callback: val => "₹" + (val >= 1000 ? (val / 1000).toFixed(0) + "k" : val)
            }
          }
        },
        plugins: {
          legend: {
            position: "top",
            labels: {
              boxWidth: 10,
              color: textColor,
              font: { size: 11, family: "Plus Jakarta Sans", weight: "600" }
            }
          }
        }
      }
    });
  }
}

// =========================================================
// 5. PAYMENT QUEUE & TABLE
// =========================================================

async function loadPayments(showFeedback = true) {
  try {
    const searchVal = document.getElementById("tableSearch")?.value || "";
    const activeTab = document.querySelector(".filter-tab.active");
    const statusVal = activeTab ? activeTab.dataset.status : "";
    const scoreVal = document.getElementById("filterScore")?.value || "";

    const params = new URLSearchParams();
    if (searchVal) params.append("search", searchVal);
    if (statusVal) params.append("status", statusVal);
    if (scoreVal) params.append("score_tier", scoreVal);

    const res = await fetch(`/api/payments?${params.toString()}`);
    if (!res.ok) throw new Error("Failed to fetch payments");
    paymentsData = await res.json();

    // Update Queue Count Badge in Sidebar
    const queueBadge = document.getElementById("tabCountQueue");
    if (queueBadge) {
      const actionable = paymentsData.filter(p => !["RECOVERED", "RECOVERY_STOPPED", "FAILED_PERMANENTLY"].includes(p.status)).length;
      queueBadge.textContent = actionable;
    }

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
  document.querySelectorAll(".filter-tab").forEach(tab => {
    if (tab.dataset.status === status) {
      tab.classList.add("active");
    } else {
      tab.classList.remove("active");
    }
  });
  loadPayments(false);
}

function renderTable(payments) {
  const tbody = document.getElementById("paymentsTableBody");
  if (!tbody) return;

  if (!payments || payments.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" class="text-center py-12 text-[var(--text-muted)]">
          <div class="flex flex-col items-center justify-center space-y-2">
            <i data-lucide="inbox" class="w-8 h-8 text-[var(--text-dim)]"></i>
            <span class="text-xs font-semibold">No payment cases matching current filters.</span>
          </div>
        </td>
      </tr>
    `;
    lucide.createIcons();
    return;
  }

  tbody.innerHTML = payments.map(p => {
    // Score Badge Class
    let scoreClass = "badge-score-low";
    if (p.recovery_score >= 70) scoreClass = "badge-score-high";
    else if (p.recovery_score >= 40) scoreClass = "badge-score-med";

    // Status Badge Style
    let statusClass = "pending";
    let statusLabel = p.status.replace(/_/g, " ");
    let pulseDot = "";

    if (p.status === "RECOVERED") {
      statusClass = "recovered";
      statusLabel = "Recovered";
      pulseDot = '<span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>';
    } else if (p.status === "RECOVERY_STOPPED" || p.status === "FAILED_PERMANENTLY") {
      statusClass = "stopped";
      statusLabel = "Stopped";
    } else if (p.status === "RETRY_SCHEDULED") {
      statusClass = "scheduled";
      statusLabel = "Retry Scheduled";
    } else if (p.status === "UPDATE_REQUESTED") {
      statusClass = "pending";
      statusLabel = "Card Update Sent";
    } else if (p.status === "REMINDER_SENT") {
      statusClass = "pending";
      statusLabel = "Reminder Sent";
    }

    const statusBadge = `
      <span class="status-pill-clean ${statusClass}">
        ${pulseDot}${statusLabel}
      </span>
    `;

    // Recommendation Tag
    let recBadgeColor = "text-[var(--text-main)]";
    if (p.recommended_action === "STOP_RECOVERY") recBadgeColor = "text-rose-600 dark:text-rose-400";
    else if (p.recommended_action === "UPDATE_PAYMENT_METHOD") recBadgeColor = "text-amber-600 dark:text-amber-400";
    else if (p.recommended_action.includes("RETRY")) recBadgeColor = "text-emerald-600 dark:text-emerald-400";

    const recBadge = `
      <span class="action-badge-clean ${recBadgeColor}">
        ${p.recommended_action}
      </span>
    `;

    // Customer initials
    const initials = (p.customer_name || "CU").split(" ").map(n => n[0]).join("").toUpperCase().slice(0, 2);
    const prevWins = p.customer?.previous_successful_payments ?? 0;
    const prevFails = p.customer?.previous_failures ?? 0;
    const reasonClean = p.failure_reason.replace(/_/g, " ");
    const isTerminal = ["RECOVERED", "RECOVERY_STOPPED", "FAILED_PERMANENTLY"].includes(p.status);

    return `
      <tr class="hover:bg-[var(--bg-subtle)] transition-colors">
        <td class="px-4 py-3 font-mono font-bold text-[var(--text-main)] text-xs">
          ${p.id}
        </td>

        <td class="px-4 py-3">
          <div class="flex items-center space-x-2.5">
            <div class="w-7 h-7 rounded-lg bg-[var(--bg-subtle)] border border-[var(--border)] text-[var(--text-main)] flex items-center justify-center font-bold text-[11px] shrink-0">
              ${initials}
            </div>
            <div>
              <div class="font-bold text-[var(--text-main)] text-xs">${p.customer_name || 'Anonymous'}</div>
              <div class="text-[10px] text-[var(--text-muted)]">
                ${prevWins} wins • ${prevFails} fails
              </div>
            </div>
          </div>
        </td>

        <td class="px-4 py-3 font-bold text-[var(--text-main)] font-mono text-xs">
          ${formatINR(p.amount)}
        </td>

        <td class="px-4 py-3">
          <span class="px-2 py-0.5 rounded bg-[var(--bg-subtle)] border border-[var(--border)] text-[var(--text-muted)] text-[11px] capitalize font-medium">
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
            <button onclick="executeQuickAction('${p.id}')" title="Execute Recommended Recovery Action" class="px-2.5 py-1 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-600 hover:text-white border border-emerald-500/30 text-xs font-bold transition-all inline-flex items-center gap-1">
              <i data-lucide="zap" class="w-3 h-3"></i>
              <span>Execute</span>
            </button>
          ` : ''}
          <button onclick="openDetailsModal('${p.id}')" title="View Detailed Case & AI Reasoning" class="btn-secondary-action py-1 px-2.5 text-xs">
            <span>Details</span>
          </button>
        </td>
      </tr>
    `;
  }).join("");

  lucide.createIcons();
}

// =========================================================
// 6. CUSTOMER DIRECTORY
// =========================================================

async function loadCustomerCount() {
  try {
    const res = await fetch("/api/payments/directory/customers");
    if (!res.ok) return;
    customersData = await res.json();
    const badge = document.getElementById("tabCountCustomers");
    if (badge) badge.textContent = customersData.length;
  } catch (e) {
    console.error(e);
  }
}

async function loadCustomers(showFeedback = true) {
  try {
    const res = await fetch("/api/payments/directory/customers");
    if (!res.ok) throw new Error("Failed to load customers");
    customersData = await res.json();

    const badge = document.getElementById("tabCountCustomers");
    if (badge) badge.textContent = customersData.length;

    const tbody = document.getElementById("customersTableBody");
    if (!tbody) return;

    if (customersData.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center py-10 text-[var(--text-muted)]">
            No customers found.
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = customersData.map(c => {
      let tierClass = "tier-badge-standard";
      if (c.trust_tier === "VIP") tierClass = "tier-badge-vip";
      else if (c.trust_tier === "HIGH") tierClass = "tier-badge-high";
      else if (c.trust_tier === "AT_RISK") tierClass = "tier-badge-at-risk";

      const initials = (c.name || "CU").split(" ").map(n => n[0]).join("").toUpperCase().slice(0, 2);

      return `
        <tr class="hover:bg-[var(--bg-subtle)] transition-colors">
          <td class="px-4 py-3">
            <div class="flex items-center space-x-2.5">
              <div class="w-8 h-8 rounded-lg bg-[var(--bg-subtle)] border border-[var(--border)] text-[var(--text-main)] flex items-center justify-center font-bold text-xs shrink-0">
                ${initials}
              </div>
              <div>
                <div class="font-bold text-[var(--text-main)] text-xs">${c.name}</div>
                <div class="text-[10px] text-[var(--text-dim)] font-mono">${c.id}</div>
              </div>
            </div>
          </td>

          <td class="px-4 py-3 text-[var(--text-muted)] text-xs">
            <div>${c.email || 'N/A'}</div>
            <div class="text-[10px] text-[var(--text-dim)]">${c.phone || 'N/A'}</div>
          </td>

          <td class="px-4 py-3">
            <span class="${tierClass}">
              <i data-lucide="shield" class="w-3 h-3"></i>
              ${c.trust_tier}
            </span>
          </td>

          <td class="px-4 py-3">
            <div class="flex items-center space-x-2 text-xs font-semibold">
              <span class="text-emerald-600 dark:text-emerald-400 font-bold font-mono">${c.previous_successful_payments} wins</span>
              <span class="text-[var(--text-dim)]">•</span>
              <span class="text-rose-600 dark:text-rose-400 font-bold font-mono">${c.previous_failures} fails</span>
            </div>
          </td>

          <td class="px-4 py-3 font-bold text-[var(--text-main)] font-mono text-xs">
            ${formatINR(c.total_spent)}
          </td>

          <td class="px-4 py-3 font-mono font-bold text-indigo-600 dark:text-indigo-400 text-xs">
            ${c.payment_count} cases
          </td>

          <td class="px-4 py-3 text-right">
            <button onclick="filterByCustomer('${c.name}')" class="btn-secondary-action py-1 px-2.5 text-xs">
              <i data-lucide="search" class="w-3 h-3 text-indigo-500"></i>
              <span>View Cases</span>
            </button>
          </td>
        </tr>
      `;
    }).join("");

    lucide.createIcons();
  } catch (err) {
    console.error(err);
    if (showFeedback) showToast("Failed to load customer directory", "error");
  }
}

function filterByCustomer(customerName) {
  switchView("queue");
  const searchInput = document.getElementById("tableSearch");
  if (searchInput) {
    searchInput.value = customerName;
    loadPayments(false);
  }
}

// =========================================================
// 7. LIVE AUDIT TRAIL LOGS
// =========================================================

async function loadLogs(showFeedback = true) {
  try {
    const res = await fetch("/api/payments/directory/logs?limit=60");
    if (!res.ok) throw new Error("Failed to load audit logs");
    logsData = await res.json();

    const container = document.getElementById("liveAuditStreamContainer");
    if (!container) return;

    if (logsData.length === 0) {
      container.innerHTML = `<div class="text-xs text-[var(--text-muted)] text-center py-10">No logs recorded yet.</div>`;
      return;
    }

    container.innerHTML = logsData.map(l => {
      let resultBadge = "bg-[var(--bg-subtle)] text-[var(--text-muted)]";
      if (l.result === "SUCCESS") resultBadge = "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30";
      else if (l.result?.includes("FAILED") || l.result === "HALTED") resultBadge = "bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 border border-rose-500/30";
      else if (l.result === "PENDING") resultBadge = "bg-amber-50 dark:bg-amber-950/40 text-amber-600 dark:text-amber-400 border border-amber-500/30";

      const timeStr = new Date(l.created_at).toLocaleString('en-IN', {
        month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit'
      });

      return `
        <div class="p-3.5 rounded-xl bg-[var(--bg-card)] border border-[var(--border)] hover:border-[var(--border-strong)] transition-all text-xs">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-1.5">
            <div class="flex items-center space-x-2">
              <span class="font-bold text-[var(--text-main)] font-mono text-[11px] bg-[var(--bg-subtle)] px-2 py-0.5 rounded border border-[var(--border)]">
                ${l.payment_id}
              </span>
              <span class="font-bold text-[var(--text-main)]">${l.customer_name}</span>
              <span class="text-[var(--text-muted)] font-mono">(${formatINR(l.amount)})</span>
            </div>
            <div class="flex items-center space-x-2 text-[10px]">
              <span class="px-2 py-0.5 rounded font-bold uppercase tracking-wider ${resultBadge}">
                ${l.result || 'RECORDED'}
              </span>
              <span class="text-[var(--text-dim)] font-mono">${timeStr}</span>
            </div>
          </div>

          <div class="flex items-center space-x-2 text-[11px] text-[var(--text-muted)] mb-1">
            <span class="font-bold text-indigo-600 dark:text-indigo-400">${l.action_taken}</span>
            <span>•</span>
            <span>Type: <strong>${l.execution_type}</strong></span>
            <span>•</span>
            <span>Channel: <strong>${l.communication_channel || 'SYSTEM'}</strong></span>
            ${l.status_before ? `<span>• Transition: <code class="text-[10px] bg-[var(--bg-subtle)] px-1 rounded">${l.status_before} → ${l.status_after}</code></span>` : ''}
          </div>

          <p class="text-[var(--text-main)] bg-[var(--bg-subtle)] p-2.5 rounded-lg border border-[var(--border)] text-[11px] mt-1.5 font-medium leading-relaxed">
            ${l.notes || 'Activity recorded.'}
          </p>
        </div>
      `;
    }).join("");

    lucide.createIcons();
  } catch (err) {
    console.error(err);
    if (showFeedback) showToast("Failed to load audit logs", "error");
  }
}

// =========================================================
// 8. ACTIONS & SIMULATIONS
// =========================================================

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
    await loadAnalytics(true);
    await loadPayments(false);
    await loadCustomerCount();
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
    await loadAnalytics(true);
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

    showToast(`🎲 Advanced outcomes for ${data.processed_count} queued cases!`, "success");
    await loadAnalytics(true);
    await loadPayments(false);
    await loadCustomerCount();
  } catch (err) {
    console.error(err);
    showToast("Error advancing simulations", "error");
  }
}

async function generateRandomPayment() {
  try {
    const res = await fetch("/api/simulation/generate-random-failure", { method: "POST" });
    if (!res.ok) throw new Error("Failed generating random payment");
    const p = await res.json();

    showToast(`🎲 Ingested random failure: ${p.customer_name} (${formatINR(p.amount)}) - ${p.failure_reason}`, "info");
    await loadAnalytics(true);
    await loadPayments(false);
    await loadCustomerCount();
  } catch (err) {
    console.error(err);
    showToast("Failed to generate random failure", "error");
  }
}

async function resetDataset() {
  if (!confirm("Reset database to default sample dataset?")) return;
  try {
    const res = await fetch("/api/simulation/seed", { method: "POST" });
    if (!res.ok) throw new Error("Reset failed");
    showToast("🔄 Dataset reset successfully to specifications!", "success");
    await loadAnalytics(true);
    await loadPayments(false);
    await loadCustomerCount();
  } catch (err) {
    console.error(err);
    showToast("Reset failed", "error");
  }
}

// =========================================================
// 9. CASE DETAILS MODAL
// =========================================================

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
    document.getElementById("modalCommPreview").textContent = commLog ? commLog.communication_content : "AI communication template will generate upon executing reminder or card update.";

    const logsContainer = document.getElementById("modalAuditLogs");
    if (logs.length === 0) {
      logsContainer.innerHTML = `<div class="text-xs text-[var(--text-muted)]">No logs recorded yet.</div>`;
    } else {
      logsContainer.innerHTML = logs.map(l => `
        <div class="p-2.5 rounded-lg bg-[var(--bg-subtle)] border border-[var(--border)] text-[11px]">
          <div class="flex justify-between font-mono text-[var(--text-muted)] mb-1">
            <span class="font-bold text-[var(--text-main)]">${l.action_taken}</span>
            <span>${new Date(l.created_at).toLocaleTimeString()}</span>
          </div>
          <p class="text-[var(--text-main)]">${l.notes || ''}</p>
        </div>
      `).join("");
    }

    document.getElementById("modalDetails").classList.remove("hidden");
    lucide.createIcons();
  } catch (err) {
    console.error(err);
    showToast("Failed loading case details", "error");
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

async function reanalyzeModalPayment() {
  if (!currentSelectedPayment) return;
  try {
    const res = await fetch(`/api/payments/${currentSelectedPayment.id}/analyze`, { method: "POST" });
    if (!res.ok) throw new Error("Re-analysis failed");
    showToast("🧠 AI re-analysis completed!", "success");
    await openDetailsModal(currentSelectedPayment.id);
    await loadPayments(false);
    await loadAnalytics(true);
  } catch (err) {
    console.error(err);
    showToast("Failed to re-analyze payment", "error");
  }
}

async function simulateModalOutcome(forcedResult) {
  if (!currentSelectedPayment) return;
  try {
    const res = await fetch("/api/simulation/outcome", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ payment_id: currentSelectedPayment.id, force_result: forcedResult })
    });
    if (!res.ok) throw new Error("Simulation failed");
    const data = await res.json();
    showToast(data.message || `Outcome simulated: ${forcedResult}`, "info");
    await openDetailsModal(currentSelectedPayment.id);
    await loadPayments(false);
    await loadAnalytics(true);
    await loadCustomerCount();
  } catch (err) {
    console.error(err);
    showToast("Failed to simulate outcome", "error");
  }
}

function copyCommText() {
  const text = document.getElementById("modalCommPreview")?.textContent;
  if (text) {
    navigator.clipboard.writeText(text);
    showToast("📋 Copied communication template to clipboard!", "success");
  }
}

// =========================================================
// 10. WEBHOOK MODAL & DEMO PRESETS
// =========================================================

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
      throw new Error(err.detail || "Webhook simulation failed");
    }
    const data = await res.json();

    closeWebhookModal();
    showToast(`✅ Payment ${data.id} ingested (AI Score: ${data.recovery_score}/100)`, "success");
    await loadAnalytics(true);
    await loadPayments(false);
    await loadCustomerCount();
  } catch (err) {
    console.error(err);
    showToast(err.message || "Failed submitting webhook", "error");
  }
}

// =========================================================
// 11. TOAST NOTIFICATIONS
// =========================================================

function showToast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  if (!container) return;

  const toast = document.createElement("div");
  toast.className = "toast-box";

  let icon = "info";
  let color = "text-indigo-500";
  if (type === "success") {
    icon = "check-circle-2";
    color = "text-emerald-500";
  } else if (type === "error") {
    icon = "alert-circle";
    color = "text-rose-500";
  }

  toast.innerHTML = `
    <i data-lucide="${icon}" class="w-4 h-4 ${color} shrink-0"></i>
    <span class="text-xs">${message}</span>
  `;

  container.appendChild(toast);
  lucide.createIcons();

  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(10px)";
    toast.style.transition = "all 0.25s ease";
    setTimeout(() => toast.remove(), 250);
  }, 3500);
}
