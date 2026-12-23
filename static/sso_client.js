const SSO_BASE_URL = "http://127.0.0.1:8010";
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
    document.querySelectorAll("[data-sso-username]").forEach(el => {
        el.textContent = username;
    });
}

async function syncSsoTokenFromUrl() {
    const url = new URL(window.location.href);
    const token = url.searchParams.get("sso_token");
    if (!token) return false;

    setSsoToken(token);
    url.searchParams.delete("sso_token");
    window.history.replaceState({}, "", url.toString());

    try {
        const res = await fetch(`${SSO_BASE_URL}/api/auth/me`, {
            headers: { Authorization: `Bearer ${token}` }
        });
        if (res.ok) {
            const data = await res.json();
            const me = data.user || data;
            const uid = me.id ?? me.user_id ?? "";
            const uname = me.full_name || me.name || me.username || me.email || "Tài khoản SSO";
            if (uid !== "") localStorage.setItem("user_id", String(uid));
            applySsoUsername(uname);
        }
    } catch (err) {
        console.warn("Không lấy được thông tin user từ SSO:", err);
    }

    try {
        await fetch("/api/auth/sso-session", {
            method: "POST",
            headers: buildAuthHeaders()
        });
    } catch (err) {
        console.warn("Không đồng bộ được /api/auth/sso-session:", err);
    }

    return true;
}

async function initSsoSession() {
    await syncSsoTokenFromUrl();
    const token = getSsoToken();
    if (!token) {
        return { authenticated: false };
    }

    const cachedName = localStorage.getItem("username");
    if (cachedName) {
        applySsoUsername(cachedName);
    }

    try {
        const res = await fetch(`${SSO_BASE_URL}/api/auth/me`, {
            headers: { Authorization: `Bearer ${token}` }
        });
        if (!res.ok) {
            return { authenticated: false };
        }
        const data = await res.json();
        const me = data.user || data;
        const uid = me.id ?? me.user_id ?? "";
        const uname = me.full_name || me.name || me.username || me.email || cachedName || "Tài khoản SSO";
        if (uid !== "") localStorage.setItem("user_id", String(uid));
        applySsoUsername(uname);
        return { authenticated: true, user: me };
    } catch (err) {
        return { authenticated: Boolean(cachedName) };
    }
}