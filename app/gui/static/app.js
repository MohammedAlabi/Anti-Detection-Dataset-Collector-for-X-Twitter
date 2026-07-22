/* ==========================================================================
   Enterprise Web Dashboard Application Logic for X Dataset Collector
   ========================================================================== */

let currentTable = 'tweets';
let currentPage = 1;
let searchTimeout = null;
let pollTimer = null;

document.addEventListener('DOMContentLoaded', () => {
    fetchSession();
    fetchConfig();
    fetchSummary();
    fetchTableData();

    // Check status once on initial load
    fetchStatus();
});

// Helper for dynamic polling during scraping
function startAdaptivePolling() {
    if (!pollTimer) {
        pollTimer = setInterval(async () => {
            const isRunning = await fetchStatus();
            if (isRunning) {
                fetchSummary();
            } else {
                stopAdaptivePolling();
                fetchSummary();
                fetchTableData();
            }
        }, 2000);
    }
}

function stopAdaptivePolling() {
    if (pollTimer) {
        clearInterval(pollTimer);
        pollTimer = null;
    }
}

// 1. Fetch Session Status & Update Navbar Header
async function fetchSession() {
    try {
        const res = await fetch('/api/session');
        const data = await res.json();

        const navSession = document.getElementById('navSession');
        const loginBanner = document.getElementById('loginBanner');
        const expiredBanner = document.getElementById('expiredBanner');

        // Reset banners
        loginBanner.classList.add('hidden');
        expiredBanner.classList.add('hidden');

        if (data.is_logged_in) {
            const userName = data.username || 'المتصل';
            navSession.innerHTML = `
                <div class="user-welcome-box">
                    <span class="user-label">مرحباً بك:</span>
                    <span class="user-name">${escapeHtml(userName)}</span>
                </div>
                <button class="btn btn-danger-outline btn-sm" onclick="triggerLogout()">
                    تسجيل الخروج
                </button>
            `;
        } else if (data.session_expired) {
            // Session file exists but auth cookies are missing
            navSession.innerHTML = `
                <button class="btn btn-danger btn-sm" onclick="triggerLogin()">
                    تجديد الجلسة الآن
                </button>
            `;
            expiredBanner.classList.remove('hidden');
        } else {
            // No session file at all
            navSession.innerHTML = `
                <button id="btnNavLogin" class="btn btn-primary" onclick="triggerLogin()">
                    تسجيل الدخول بالمتصفح
                </button>
            `;
            loginBanner.classList.remove('hidden');
        }
    } catch (e) {
        console.error('Error checking session status:', e);
    }
}

// 2. Trigger Logout
async function triggerLogout() {
    if (!confirm('هل أنت تأكد من رغبتك في تسجيل الخروج وتصفير الجلسة الحالية؟')) {
        return;
    }

    try {
        const res = await fetch('/api/logout', { method: 'POST' });
        const data = await res.json();
        alert(data.message);
        fetchSession();
    } catch (e) {
        alert('حدث خطأ أثناء تنفيذ تسجيل الخروج!');
    }
}

// 3. Fetch User Config
async function fetchConfig() {
    try {
        const res = await fetch('/api/config');
        const data = await res.json();
        if (data.target_username) {
            document.getElementById('inputUsernames').value = data.target_username;
        }
        if (data.limit !== undefined && data.limit !== null) {
            document.getElementById('inputLimit').value = data.limit;
        }
        if (data.lang) {
            document.getElementById('selectLang').value = data.lang;
        }
        if (data.save_media !== undefined) {
            document.getElementById('checkSaveMedia').checked = data.save_media;
        }
    } catch (e) {
        console.error('Error fetching config:', e);
    }
}

// 4. Fetch Dataset Summary Metrics
async function fetchSummary() {
    try {
        const res = await fetch('/api/summary');
        const data = await res.json();

        document.getElementById('valTotalTweets').textContent = (data.total_tweets || 0).toLocaleString();
        document.getElementById('valTotalReplies').textContent = (data.total_replies || 0).toLocaleString();
        document.getElementById('valTotalUsers').textContent = (data.total_users || 0).toLocaleString();
        document.getElementById('valTotalMedia').textContent = (data.total_media_records || 0).toLocaleString();

        const sizes = data.file_sizes_kb || {};
        document.getElementById('sizeTweets').textContent = `tweets.csv: ${sizes['tweets.csv'] || 0} KB`;
        document.getElementById('sizeReplies').textContent = `replies.csv: ${sizes['replies.csv'] || 0} KB`;

        const users = (data.users_list || []).map(u => `@${u}`).join(', ');
        document.getElementById('listUsers').textContent = users ? `الحسابات: ${users}` : 'لا توجد حسابات مجمعة';

        const mb = data.media_breakdown || {};
        document.getElementById('valMediaDownloaded').textContent = `المنزلة محلياً: ${mb.downloaded_files || 0} | الروابط: ${mb.links_only || 0}`;
    } catch (e) {
        console.error('Error fetching summary:', e);
    }
}

// 5. Poll Status & Live Logs Stream
async function fetchStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();

        const indicator = document.getElementById('statusIndicator');
        const btnStart = document.getElementById('btnStartScrape');

        if (data.is_running) {
            indicator.textContent = `نشط: ${data.message}`;
            indicator.className = 'status-tag running';
            btnStart.disabled = true;
            btnStart.textContent = 'جاري جمع البيانات...';
        } else {
            indicator.textContent = 'خامل';
            indicator.className = 'status-tag idle';
            btnStart.disabled = false;
            btnStart.textContent = 'بدء عملية جلب البيانات';
        }

        // Render logs
        const term = document.getElementById('terminalLogs');
        if (data.logs && data.logs.length > 0) {
            term.innerHTML = data.logs.map(line => {
                let cls = 'log-line';
                if (line.includes('ERROR') || line.includes('Error')) cls += ' error';
                if (line.includes('Starting') || line.includes('Finished') || line.includes('completed')) cls += ' system';
                return `<div class="${cls}">${escapeHtml(line)}</div>`;
            }).join('');
            term.scrollTop = term.scrollHeight;
        }

        if (data.is_running) {
            startAdaptivePolling();
        }

        return data.is_running;
    } catch (e) {
        console.error('Error fetching status:', e);
        return false;
    }
}

// 6. Trigger Scraping Job
async function startScraping() {
    const username = document.getElementById('inputUsernames').value.trim();
    const limit = parseInt(document.getElementById('inputLimit').value) || null;
    const lang = document.getElementById('selectLang').value;
    const save_media = document.getElementById('checkSaveMedia').checked;

    if (!username) {
        alert('الرجاء إدخال اسم الحساب المستهدف!');
        return;
    }

    try {
        const res = await fetch('/api/scrape', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                target_username: username,
                limit: limit,
                lang: lang,
                save_media: save_media
            })
        });
        const data = await res.json();
        if (data.status === 'error') {
            alert(data.message);
        } else {
            fetchStatus();
            startAdaptivePolling();
        }
    } catch (e) {
        alert('حدث خطأ أثناء إرسال طلب الجلب!');
    }
}

// 7. Trigger Browser Login
async function triggerLogin() {
    try {
        const res = await fetch('/api/login', { method: 'POST' });
        const data = await res.json();
        alert(data.message);
        setTimeout(fetchSession, 3000);
    } catch (e) {
        alert('حدث خطأ في تشغيل تسجيل الدخول!');
    }
}

// 8. Clean Targeted User Data
async function triggerCleanUser() {
    const username = document.getElementById('inputUsernames').value.trim();
    if (!username) {
        alert('يرجى تحديد اسم الحساب المطلوب تنظيف بياناته في الخانة أعلاه!');
        return;
    }

    if (!confirm(`هل أنت تأكد من رغبتك في مسح وتنظيف كافة بيانات وتغريدات الحساب @${username}؟`)) {
        return;
    }

    try {
        const res = await fetch('/api/clean', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                username: username,
                clean_data: true,
                clean_media: true
            })
        });
        const data = await res.json();
        alert(data.message);
        fetchSummary();
        fetchTableData();
    } catch (e) {
        alert('حدث خطأ أثناء تنفيذ الحذف!');
    }
}

// 9. Clean ALL Data
async function triggerCleanAll() {
    if (!confirm('تحذير: هل أنت متأكد من رغبتك في حذف ومسح كافة البيانات والتغريدات لجميع المستخدمين؟')) {
        return;
    }

    try {
        const res = await fetch('/api/clean', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ clean_all: true })
        });
        const data = await res.json();
        alert(data.message);
        fetchSummary();
        fetchTableData();
    } catch (e) {
        alert('حدث خطأ أثناء الحذف الشامل!');
    }
}

// 10. File Export Helpers
function exportCurrentTable() {
    window.open(`/api/export/${currentTable}`, '_blank');
}

function exportSummaryJSON() {
    window.open('/api/export/summary', '_blank');
}

// 11. Interactive Data Table Logic
function switchTable(name) {
    currentTable = name;
    currentPage = 1;
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    event.target.classList.add('active');
    fetchTableData();
}

function debounceSearch() {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => {
        currentPage = 1;
        fetchTableData();
    }, 400);
}

async function fetchTableData() {
    const search = document.getElementById('tableSearch').value.trim();
    try {
        const res = await fetch(`/api/data/${currentTable}?page=${currentPage}&limit=15&search=${encodeURIComponent(search)}`);
        const result = await res.json();

        const thead = document.getElementById('tableHead');
        const tbody = document.getElementById('tableBody');
        const pageInfo = document.getElementById('pageInfo');

        if (result.error || !result.data || result.data.length === 0) {
            thead.innerHTML = '<tr><th>البيانات</th></tr>';
            tbody.innerHTML = '<tr><td>لا توجد بيانات متاحة في هذا الجدول حالياً.</td></tr>';
            pageInfo.textContent = 'الصفحة 1 من 1';
            return;
        }

        const cols = result.columns || Object.keys(result.data[0]);
        thead.innerHTML = `<tr>${cols.map(c => `<th>${escapeHtml(c)}</th>`).join('')}</tr>`;

        tbody.innerHTML = result.data.map(row => {
            return `<tr>${cols.map(c => `<td>${escapeHtml(row[c] || '')}</td>`).join('')}</tr>`;
        }).join('');

        pageInfo.textContent = `الصفحة ${result.page} من ${result.pages} (إجمالي السجلات: ${result.total})`;
        document.getElementById('btnPrevPage').disabled = result.page <= 1;
        document.getElementById('btnNextPage').disabled = result.page >= result.pages;
    } catch (e) {
        console.error('Error fetching table data:', e);
    }
}

function changePage(delta) {
    currentPage += delta;
    if (currentPage < 1) currentPage = 1;
    fetchTableData();
}

function escapeHtml(str) {
    if (!str) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}
