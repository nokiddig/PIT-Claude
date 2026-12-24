/* Vulntrack progressive enhancement. Every feature works without JavaScript through plain forms;
   this file only adds the create dialog, the Markdown toolbar/preview and small conveniences.
   No inline handlers: behaviour is attached through data-* attributes (CSP script-src 'self'). */
(function () {
  "use strict";

  const csrf = () => (document.querySelector('meta[name="csrf-token"]') || {}).content || "";

  function fetchJSON(url, options) {
    const opts = Object.assign({ credentials: "same-origin" }, options || {});
    opts.headers = Object.assign({ "X-Requested-With": "fetch", "X-CSRFToken": csrf() }, opts.headers || {});
    return fetch(url, opts).then((r) => r.json().catch(() => ({})).then((data) => ({ status: r.status, data, response: r })));
  }

  /* ---------------------------------------------------------------- navigation */
  // Same breakpoint as app.css. Narrow screens open the sidebar as an overlay for the current page only;
  // wider screens collapse it in place and remember that in a cookie (core.context_processors.NAV_COOKIE)
  // so the server renders the next page already collapsed.
  const narrowNav = window.matchMedia("(max-width: 860px)");

  function syncNavToggle(shell) {
    const expanded = narrowNav.matches ? shell.classList.contains("nav-open") : !shell.classList.contains("nav-collapsed");
    document.querySelectorAll("[data-nav-toggle]").forEach((b) => b.setAttribute("aria-expanded", String(expanded)));
  }

  function toggleNav(shell) {
    if (narrowNav.matches) {
      shell.classList.toggle("nav-open");
    } else {
      const collapsed = shell.classList.toggle("nav-collapsed");
      const secure = location.protocol === "https:" ? "; Secure" : "";
      document.cookie = "vt_nav=" + (collapsed ? "collapsed; max-age=31536000" : "; max-age=0") +
        "; path=/; SameSite=Lax" + secure;
    }
    syncNavToggle(shell);
  }

  const navShell = document.querySelector(".shell");
  if (navShell) {
    syncNavToggle(navShell);
    narrowNav.addEventListener("change", () => {
      navShell.classList.remove("nav-open");
      syncNavToggle(navShell);
    });
  }

  document.addEventListener("click", (event) => {
    if (navShell && event.target.closest("[data-nav-toggle]")) {
      toggleNav(navShell);
      return;
    }
    if (navShell && navShell.classList.contains("nav-open") && !event.target.closest(".sidebar")) {
      navShell.classList.remove("nav-open");
      syncNavToggle(navShell);
    }

    const close = event.target.closest("[data-dismiss]");
    if (close) close.closest(".msg").remove();
  });

  // Close the user menu when clicking elsewhere.
  document.addEventListener("click", (event) => {
    document.querySelectorAll("details.user-menu[open]").forEach((d) => {
      if (!d.contains(event.target)) d.removeAttribute("open");
    });
  });

  /* ---------------------------------------------------------------- confirmations & auto submit */
  document.addEventListener("submit", (event) => {
    const form = event.target;
    const button = event.submitter;
    const message = (button && button.dataset.confirm) || form.dataset.confirm;
    if (message && !window.confirm(message)) event.preventDefault();
  });

  document.addEventListener("change", (event) => {
    const el = event.target;
    if (el.matches("[data-autosubmit]")) el.form.requestSubmit();
  });

  /* ---------------------------------------------------------------- status form helpers */
  function syncStatusForm(form) {
    const select = form.querySelector('select[name="status"]');
    if (!select) return;
    const value = select.value;
    // Closing makes the note mandatory (it becomes the Final comment); tell assistive tech too.
    const closing = value === "fixed" || value === "wont_fix";
    const note = form.querySelector('textarea[name="note"]');
    if (note) note.setAttribute("aria-required", String(closing));
    form.querySelectorAll("[data-warn-when]").forEach((el) => {
      el.hidden = el.dataset.warnWhen.split(" ").indexOf(value) === -1;
    });
  }
  document.querySelectorAll("form[data-status-form]").forEach((form) => {
    syncStatusForm(form);
    form.addEventListener("change", () => syncStatusForm(form));
  });

  /* ---------------------------------------------------------------- fields shown for one choice */
  // data-show-for="name=value": visible only while the radio or select called `name` holds `value`.
  function syncShowFor(form) {
    form.querySelectorAll("[data-show-for]").forEach((el) => {
      const [name, value] = el.dataset.showFor.split("=");
      const input = form.querySelector(`[name="${name}"]:checked, select[name="${name}"]`);
      el.hidden = !input || input.value !== value;
    });
  }
  document.querySelectorAll("form").forEach((form) => {
    if (!form.querySelector("[data-show-for]")) return;
    syncShowFor(form);
    form.addEventListener("change", () => syncShowFor(form));
  });

  /* ---------------------------------------------------------------- markdown editor */
  function surround(textarea, before, after, placeholder) {
    const { selectionStart: s, selectionEnd: e, value } = textarea;
    const selected = value.slice(s, e) || placeholder;
    textarea.setRangeText(before + selected + after, s, e, "select");
    textarea.selectionStart = s + before.length;
    textarea.selectionEnd = s + before.length + selected.length;
    textarea.focus();
    textarea.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function prefixLines(textarea, prefix) {
    const { selectionStart: s, selectionEnd: e, value } = textarea;
    const lineStart = value.lastIndexOf("\n", s - 1) + 1;
    const block = value.slice(lineStart, e) || "";
    const replaced = block.split("\n").map((l) => prefix + l).join("\n");
    textarea.setRangeText(replaced, lineStart, e, "end");
    textarea.focus();
    textarea.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function insertAtCursor(textarea, text) {
    const s = textarea.selectionStart;
    const needsBreak = s > 0 && textarea.value[s - 1] !== "\n";
    textarea.setRangeText((needsBreak ? "\n" : "") + text + "\n", s, textarea.selectionEnd, "end");
    textarea.focus();
    textarea.dispatchEvent(new Event("input", { bubbles: true }));
  }

  const ACTIONS = {
    bold: (t) => surround(t, "**", "**", "chữ đậm"),
    italic: (t) => surround(t, "_", "_", "chữ nghiêng"),
    heading: (t) => prefixLines(t, "### "),
    list: (t) => prefixLines(t, "- "),
    code: (t) => surround(t, "\n```\n", "\n```\n", "code"),
    link: (t) => surround(t, "[", "](https://)", "mô tả liên kết"),
  };

  function setupEditor(wrapper) {
    const textarea = wrapper.querySelector("textarea");
    const preview = wrapper.querySelector(".md-preview");
    const status = wrapper.querySelector(".md-status");
    const fileInput = wrapper.querySelector('input[type="file"][data-md-file]');
    const uploadUrl = wrapper.dataset.uploadUrl;

    wrapper.addEventListener("click", (event) => {
      const btn = event.target.closest("button[data-md-action]");
      if (!btn) return;
      event.preventDefault();
      const action = btn.dataset.mdAction;
      if (ACTIONS[action]) return ACTIONS[action](textarea);
      if (action === "image") {
        if (uploadUrl && fileInput) return fileInput.click();
        return surround(textarea, "![", "](https://)", "mô tả ảnh");
      }
      if (action === "write" || action === "preview") {
        const showPreview = action === "preview";
        wrapper.querySelectorAll("[data-md-action=write],[data-md-action=preview]").forEach((b) =>
          b.setAttribute("aria-pressed", String(b.dataset.mdAction === action)));
        textarea.hidden = showPreview;
        preview.hidden = !showPreview;
        if (showPreview) {
          preview.textContent = "Đang tạo bản xem trước…";
          const body = new URLSearchParams({ text: textarea.value });
          fetchJSON(wrapper.dataset.previewUrl, { method: "POST", body }).then(({ status: code, data }) => {
            if (code === 200) {
              // HTML comes from the server pipeline (markdown-it with HTML disabled + nh3 sanitizer).
              preview.innerHTML = data.html || '<p class="muted">Chưa có nội dung.</p>';
            } else {
              preview.textContent = "Không tạo được bản xem trước.";
            }
          });
        }
      }
    });

    if (fileInput) {
      fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];
        if (!file) return;
        status.textContent = "Đang tải ảnh " + file.name + "…";
        status.classList.remove("is-error");
        const form = new FormData();
        form.append("file", file);
        form.append("inline", "1");
        fetchJSON(uploadUrl, { method: "POST", body: form }).then(({ status: code, data }) => {
          if (code === 201) {
            insertAtCursor(textarea, data.markdown);
            status.textContent = "Đã chèn ảnh. Lưu báo cáo để giữ thay đổi.";
          } else {
            status.textContent = data.error || "Tải ảnh thất bại. Thử lại.";
            status.classList.add("is-error");
          }
          fileInput.value = "";
        });
      });
    }
  }
  document.querySelectorAll("[data-md]").forEach(setupEditor);

  /* ---------------------------------------------------------------- create dialog */
  const dialog = document.getElementById("create-dialog");
  if (dialog) {
    const body = dialog.querySelector(".dialog__body");
    const confirmBox = dialog.querySelector(".confirm");
    let url = null;
    let dirty = false;

    function load(html) {
      body.innerHTML = html;
      body.querySelectorAll("[data-md]").forEach(setupEditor);
      const first = body.querySelector("input:not([type=hidden]), select, textarea");
      if (first) first.focus();
    }

    function form() { return body.querySelector("form"); }

    function submit() {
      const f = form();
      if (!f) return;
      const button = dialog.querySelector("[data-dialog-save]");
      button.disabled = true;
      fetchJSON(url, { method: "POST", body: new FormData(f), headers: { "X-Vulntrack-Dialog": "1" } })
        .then(({ status, data }) => {
          button.disabled = false;
          if (status === 201 && data.location) {
            dirty = false;
            window.location.assign(data.location);
          } else if (data.html) {
            confirmBox.hidden = true;
            load(data.html);  // errors stay inside the dialog so the user can fix them
          } else {
            window.alert("Không lưu được bản nháp. Kiểm tra quyền hoặc tải lại trang.");
          }
        });
    }

    function requestClose() {
      if (!dirty) return dialog.close();
      confirmBox.hidden = false;
      confirmBox.querySelector("[data-confirm-continue]").focus();
    }

    document.addEventListener("click", (event) => {
      const opener = event.target.closest("[data-open-create]");
      if (!opener) return;
      event.preventDefault();
      url = opener.dataset.dialogUrl;
      dirty = false;
      confirmBox.hidden = true;
      body.innerHTML = '<p class="muted">Đang tải…</p>';
      dialog.showModal();
      fetchJSON(url, { headers: { "X-Vulntrack-Dialog": "1" } }).then(({ status, data }) => {
        if (data.html) load(data.html);
        else body.innerHTML = '<p class="field__error">Không mở được biểu mẫu (mã ' + status + ").</p>";
      });
    });

    body.addEventListener("input", () => { dirty = true; });
    body.addEventListener("change", () => { dirty = true; });
    body.addEventListener("submit", (event) => { event.preventDefault(); submit(); });
    dialog.querySelector("[data-dialog-save]").addEventListener("click", submit);
    dialog.querySelector("[data-dialog-close]").addEventListener("click", requestClose);
    dialog.addEventListener("cancel", (event) => { event.preventDefault(); requestClose(); });  // Esc
    confirmBox.querySelector("[data-confirm-save]").addEventListener("click", submit);
    confirmBox.querySelector("[data-confirm-discard]").addEventListener("click", () => {
      dirty = false; confirmBox.hidden = true; dialog.close(); body.innerHTML = "";
    });
    confirmBox.querySelector("[data-confirm-continue]").addEventListener("click", () => { confirmBox.hidden = true; });
  }
})();
