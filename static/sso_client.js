const SSO_BASE_URL = "https://central-sso.onrender.com";
const APP_ID = "da2";

function getSsoToken() {
    return localStorage.getItem("sso_token") || "";
}

function setSsoToken(token) {
    if (token) {
        localStorage.setItem("sso_token", token);
    }
}

function clearSsoSession() {
    localStorage.removeItem("sso_token");
    localStorage.removeItem("user_id");
    localStorage.removeItem("username");
    localStorage.removeItem("sso_username");
    localStorage.removeItem("sso_role");
}

function buildAuthHeaders(extraHeaders = {}) {
    const headers = { ...extraHeaders };
    const token = getSsoToken();
    if (token && !headers["Authorization"] && !headers["X-API-Key"]) {
        headers["Authorization"] = `Bearer ${token}`;
    }
    headers["X-App-Id"] = APP_ID;
    return headers;
}

function redirectToSsoLogin() {
    const cleanReturnUrl = `${window.location.origin}${window.location.pathname}`;
    const redirectUri = encodeURIComponent(cleanReturnUrl);
    window.location.href = `${SSO_BASE_URL}/?redirect_uri=${redirectUri}&app_id=${APP_ID}`;
}

function applySsoUsername(username) {
    if (!username) return;
    localStorage.setItem("username", username);
    localStorage.setItem("sso_username", username);

    document.querySelectorAll("[data-sso-username]").forEach((el) => {
        el.textContent = username;
    });
    document.querySelectorAll("[data-sso-login-btn]").forEach((el) => {
        el.style.display = "none";
    });
    document.querySelectorAll("[data-sso-logout-btn]").forEach((el) => {
        el.style.display = "";
    });
    document.querySelectorAll(
        ".guest-banner, .guest-notice-bar, [data-guest-banner], .guest-mode-card"
    ).forEach((el) => {
        el.style.display = "none";
    });
}

async function syncBackendSession(token) {
    if (!token) return false;
    try {
        const res = await fetch("/api/auth/sso-session", {
            method: "POST",
            credentials: "include",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`,
                "X-App-Id": APP_ID,
            },
        });
        return res.ok;
    } catch (err) {
        console.warn("Không đồng bộ được /api/auth/sso-session:", err);
        return false;
    }
}

async function syncSsoTokenFromUrl() {
    const url = new URL(window.location.href);
    const token = url.searchParams.get("sso_token");
    if (!token) return false;

    setSsoToken(token);
    url.searchParams.delete("sso_token");
    window.history.replaceState({}, "", url.toString());

    let uname = "";
    try {
        const res = await fetch(`${SSO_BASE_URL}/api/auth/me`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (res.ok) {
            const data = await res.json();
            const me = data.user || data;
            const uid = me.id ?? me.user_id ?? "";
            uname = me.full_name || me.name || me.username || me.email || "Tài khoản SSO";
            if (uid !== "") localStorage.setItem("user_id", String(uid));
            localStorage.setItem("sso_role", me.role || "user");
            applySsoUsername(uname);
        } else if (res.status === 401) {
            clearSsoSession();
            return false;
        }
    } catch (err) {
        console.warn("Không lấy được thông tin user từ SSO:", err);
    }

    const synced = await syncBackendSession(token);
    if (synced) {
        window.location.reload();
    }
    return true;
}

async function initSsoSession() {
    const hadUrlToken = await syncSsoTokenFromUrl();
    if (hadUrlToken) {
        return { authenticated: true };
    }

    const token = getSsoToken();
    if (!token) {
        return { authenticated: false };
    }

    const cachedName = localStorage.getItem("username") || localStorage.getItem("sso_username");
    if (cachedName) {
        applySsoUsername(cachedName);
    }

    try {
        const res = await fetch(`${SSO_BASE_URL}/api/auth/me`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (!res.ok) {
            if (res.status === 401) {
                clearSsoSession();
            }
            return { authenticated: false };
        }
        const data = await res.json();
        const me = data.user || data;
        const uid = me.id ?? me.user_id ?? "";
        const uname = me.full_name || me.name || me.username || me.email || cachedName || "Tài khoản SSO";
        if (uid !== "") localStorage.setItem("user_id", String(uid));
        localStorage.setItem("sso_role", me.role || "user");
        applySsoUsername(uname);

        await syncBackendSession(token);
        return { authenticated: true, user: me };
    } catch (err) {
        return { authenticated: Boolean(cachedName) };
    }
}

document.addEventListener("DOMContentLoaded", () => {
    initSsoSession();
});