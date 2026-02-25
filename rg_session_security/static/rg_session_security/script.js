/**
 * SessionSecurity — tracks user inactivity and coordinates expiry across tabs.
 *
 * Usage (rendered via rg_session_security/all.html or manually):
 *
 *   new SessionSecurity({
 *     pingUrl: "/session-security/ping/",
 *     warnAfter: 3300,    // seconds before warning dialog appears
 *     expireAfter: 3600,  // seconds before page reload / redirect
 *   });
 *
 * Optional options:
 *   events        — array of DOM event types that reset the idle timer
 *                   (default: mousemove, scroll, keyup, click, touch*)
 *   returnToUrl   — URL to redirect to on expiry; defaults to page reload
 */

const ACTIVITY_EVENTS = [
    // 'mousemove', // Too noisy
    'scroll',
    'keyup',
    'click',
    'touchstart',
    'touchend',
    'touchmove',
    'visibilitychange',
];

class SessionSecurity {
    constructor(options) {
        this.pingUrl = options.pingUrl;
        this.warnAfter = options.warnAfter;
        this.expireAfter = options.expireAfter;
        this.returnToUrl = options.returnToUrl;

        this.lastActivity = new Date();
        this.timeout = null;
        this.counterInterval = null;
        this.counterStarted = false;
        this.expired = false;

        this._warningEl = document.getElementById("session_security_warning");
        this._counterEl = document.getElementById("session_security_counter");

        this._boundActivity = this._activity.bind(this);
        for (const event of ACTIVITY_EVENTS) {
            document.addEventListener(event, this._boundActivity, { passive: true });
        }

        this._apply();
    }

    /** Redirect or reload when the session expires. */
    expire() {
        if (this.expired) return;
        this.expired = true;
        if (this.returnToUrl) {
            window.location.href = this.returnToUrl;
        } else {
            window.location.reload();
        }
    }

    showWarning() {
        if (!this._warningEl) return;
        this._warningEl.classList.add("session-security--visible");
        this._warningEl.removeAttribute("aria-hidden");
        this._warningEl.focus();
    }

    hideWarning() {
        if (!this._warningEl) return;
        this._warningEl.classList.remove("session-security--visible");
        this._warningEl.setAttribute("aria-hidden", "true");
    }

    /** Called on every tracked DOM event (throttled to once per second). */
    _activity() {
        const now = new Date();
        if (now - this.lastActivity < 1000) return;

        const idleFor = Math.floor((now - this.lastActivity) / 1000);
        this.lastActivity = now;

        if (idleFor >= this.expireAfter) {
            this.expire();
            return;
        }

        if (this._warningEl && this._warningEl.classList.contains("session-security--visible")) {
            // User came back — inform the server so other tabs don't expire
            this._ping();
            this.hideWarning();
        }
    }

    /** Send idle time to the server and process the response. */
    _ping() {
        const idleFor = Math.floor((new Date() - this.lastActivity) / 1000);
        const url = new URL(this.pingUrl, window.location.origin);
        url.searchParams.set("idleFor", idleFor);

        fetch(url.toString(), {
            headers: { "X-Requested-With": "XMLHttpRequest" },
            credentials: "same-origin",
        })
            .then((r) => r.json())
            .then((data) => this._pong(data))
            .catch(() => this._apply());
    }

    /** Process the server's ping response. */
    _pong(data) {
        if (data === "logout") {
            this.expire();
            return;
        }
        // Server returns seconds the session has been idle
        const now = new Date();
        this.lastActivity = new Date(now.getTime() - data * 1000);
        this._apply();
    }

    /** Show/hide warning and schedule the next ping. */
    _apply() {
        clearTimeout(this.timeout);

        const idleFor = Math.floor((new Date() - this.lastActivity) / 1000);
        let nextPing;

        if (idleFor >= this.expireAfter) {
            this.expire();
            return;
        } else if (idleFor >= this.warnAfter) {
            if (!this.counterStarted) this._startCounter();
            this.showWarning();
            nextPing = this.expireAfter - idleFor;
        } else {
            this.hideWarning();
            if (this.counterStarted) this._stopCounter();
            nextPing = this.warnAfter - idleFor;
        }

        // Cap to 32-bit int max to avoid setTimeout overflow
        const ms = Math.min(nextPing * 1000, 2_147_483_647);
        this.timeout = setTimeout(() => this._ping(), ms);
    }

    _startCounter() {
        const timeLeft = this.expireAfter - this.warnAfter;
        if (this._counterEl) this._counterEl.textContent = String(timeLeft);

        const target = new Date(Date.now() + timeLeft * 1000);
        this.counterInterval = setInterval(() => {
            const remaining = Math.max(0, Math.floor((target - Date.now()) / 1000));
            if (this._counterEl) this._counterEl.textContent = String(remaining);
        }, 1000);

        this.counterStarted = true;
    }

    _stopCounter() {
        clearInterval(this.counterInterval);
        this.counterStarted = false;
        const timeLeft = this.expireAfter - this.warnAfter;
        if (this._counterEl) this._counterEl.textContent = String(timeLeft);
    }
}
