/* Общий скрипт сайта «Складно»: данные сборок, выбор версии для ОС и демо. */
(function () {
  "use strict";

  const BUILDS = {
    windows: {
      name: "Windows 10 и 11",
      short: "Windows",
      version: "2.7",
      url: "https://github.com/FilCodeAI/skladno/raw/main/release/windows/Skladno.exe",
      size: 23753695,
      min: "10.0.17763",
      arch: "x64",
      page: "windows.html",
      style: "Модерн",
      desc: "Основная сборка для Windows 10 и 11: значок в трее, настраиваемые горячие клавиши, история правок и предпросмотр."
    },
    windows7: {
      name: "Windows 7 / 8 / 8.1",
      short: "Windows 7",
      version: "2.7",
      url: "https://github.com/FilCodeAI/skladno/raw/main/release/windows/Skladno-win7.exe",
      size: 10495164,
      min: "6.1",
      max: "10.0",
      arch: "x86_64",
      page: "windows7.html",
      style: "Стимпанк",
      desc: "Отдельная сборка для Windows 7 SP1, 8 и 8.1 на Python 3.8 и PyInstaller 5.13."
    },
    macos: {
      name: "macOS 12+",
      short: "macOS",
      version: "2.7",
      url: "https://github.com/FilCodeAI/skladno/raw/main/release/macos/Skladno-macos-universal2.zip",
      size: 17459059,
      min: "12.0",
      arch: "universal2",
      page: "macos.html",
      style: "Киберпанк",
      desc: "Универсальное приложение для Intel и Apple Silicon: распаковать, перетащить в «Программы» и запустить через Start.command."
    },
    macos_legacy: {
      name: "macOS 10.13–11",
      short: "macOS 10.13–11",
      version: "2.7",
      url: "https://github.com/FilCodeAI/skladno/raw/main/release/macos/Skladno-macos-10.13.zip",
      size: 13586299,
      min: "10.13",
      max: "12.0",
      arch: "universal2",
      page: "macos.html",
      style: "Киберпанк",
      desc: "Сборка для старых macOS: High Sierra, Mojave, Catalina, Big Sur."
    },
    linux: {
      name: "Linux (X11)",
      short: "Linux",
      version: "2.7",
      url: "https://github.com/FilCodeAI/skladno/raw/main/release/linux/Skladno-linux-x86_64.tar.gz",
      size: 22501706,
      min: "0",
      arch: "x86_64",
      page: "linux.html",
      style: "Дизальпанк",
      desc: "Демон с глобальными горячими клавишами для X11: распаковать, chmod +x и запустить в терминале."
    },
    android: {
      name: "Android 4.4+",
      short: "Android",
      version: "2.7",
      url: "https://github.com/FilCodeAI/skladno/raw/main/release/android/skladno-2.7.apk",
      size: 1876127,
      min: "4.4",
      arch: "arm64-v8a",
      page: "android.html",
      style: "Модерн · Material",
      desc: "Клавиатура с кнопкой «Исправить всё»: установить APK, включить в настройках и выбрать «Складно»."
    },
    ios: {
      name: "iPhone / iPad",
      short: "iOS",
      version: "2.7",
      url: "https://github.com/FilCodeAI/skladno/raw/main/release/ios/Skladno-ios-unsigned.ipa",
      size: 1364397,
      min: "12.2",
      arch: "arm64",
      page: "ios.html",
      style: "Модерн · Стекло",
      desc: "Клавиатура для iOS 12.2+: подписать IPA своим Apple ID через Sideloadly или AltStore и добавить клавиатуру."
    }
  };

  const ORDER = ["windows", "windows7", "macos", "macos_legacy", "linux", "android", "ios"];

  function numbers(value) {
    return String(value || "")
      .split(/[._-]/)
      .map(part => parseInt(part, 10) || 0)
      .concat([0, 0, 0])
      .slice(0, 3);
  }

  function older(version, minVersion) {
    if (!version || !minVersion || minVersion === "0") return false;
    const a = numbers(version);
    const b = numbers(minVersion);
    const depth = String(version).split(/[._-]/).length;
    for (let i = 0; i < Math.min(depth, 3); i += 1) {
      if (a[i] !== b[i]) return a[i] < b[i];
    }
    return false;
  }

  function formatSize(bytes) {
    if (!bytes) return "";
    const mb = bytes / 1048576;
    return mb >= 1 ? mb.toFixed(1).replace(".", ",") + " МБ" : Math.round(bytes / 1024) + " КБ";
  }

  function detectSystem() {
    const ua = navigator.userAgent || "";
    const platform = (navigator.userAgentData && navigator.userAgentData.platform) || "";

    if (/iPhone|iPad|iPod/i.test(ua) || platform === "iOS") {
      const m = ua.match(/OS (\d+)[_.](\d+)/);
      return { key: "ios", version: m ? m[1] + "." + m[2] : "", label: "iPhone / iPad" };
    }
    if (/Android/i.test(ua)) {
      const m = ua.match(/Android (\d+(?:\.\d+)?)/);
      return { key: "android", version: m ? m[1] : "", label: "Android" };
    }
    if (/Windows/i.test(ua) || platform === "Windows") {
      const m = ua.match(/Windows NT (\d+)\.(\d+)/);
      return { key: "windows", version: m ? m[1] + "." + m[2] : "", label: "Windows" };
    }
    if (/Mac OS X|Macintosh/i.test(ua) || platform === "macOS") {
      const m = ua.match(/Mac OS X (\d+)[_.](\d+)/);
      return { key: "macos", version: m ? m[1] + "." + m[2] : "", label: "macOS" };
    }
    if (/Linux|X11/i.test(ua) || platform === "Linux") {
      return { key: "linux", version: "", label: "Linux" };
    }
    return { key: "", version: "", label: "не определена" };
  }

  function pickBuild(key, version) {
    if (key === "windows" && version && older(version, "10.0")) return "windows7";
    if (key === "macos" && version && older(version, "12.0")) return "macos_legacy";
    return key;
  }

  function el(id) { return document.getElementById(id); }

  function initAutoDownload() {
    const systemEl = el("auto-system");
    if (!systemEl) return;
    const system = detectSystem();
    const buildKey = pickBuild(system.key, system.version) || ORDER[0];
    const build = BUILDS[buildKey];
    const versionText = system.version ? " " + system.version : "";

    systemEl.innerHTML = system.key
      ? 'Определили: <b>' + system.label + versionText + "</b>"
      : "Систему определить не удалось — выбери сборку в списке ниже.";

    const btn = el("auto-btn");
    if (btn) {
      btn.textContent = "Скачать для " + build.short;
      btn.href = build.url;
    }
    const meta = el("auto-meta");
    if (meta) meta.textContent = "Версия " + build.version + " · " + build.arch + " · " + formatSize(build.size);
    const warn = el("auto-warn");
    if (warn) {
      if (system.version && older(system.version, build.min)) {
        warn.hidden = false;
        warn.textContent = "Похоже, у тебя " + system.label + " " + system.version + ", а сборка требует " + build.min + " или новее. Обнови систему — на старой версии приложение не запустится.";
      } else {
        warn.hidden = true;
      }
    }
    const pageLink = el("auto-page");
    if (pageLink) {
      pageLink.href = build.page;
      pageLink.textContent = "Открыть страницу для " + build.short + " →";
    }
    const heroOs = el("hero-os");
    if (heroOs && system.key) heroOs.textContent = build.short;

    const list = el("auto-list");
    if (list) {
      list.innerHTML = "";
      ORDER.forEach(key => {
        const item = BUILDS[key];
        const li = document.createElement("li");
        const left = document.createElement("span");
        left.innerHTML = item.name + '<span class="small">версия ' + item.version + " · " + formatSize(item.size) + " · " + item.arch + "</span>";
        const link = document.createElement("a");
        link.href = item.page;
        link.textContent = "страница →";
        li.append(left, link);
        list.appendChild(li);
      });
    }

    if (navigator.userAgentData && navigator.userAgentData.getHighEntropyValues) {
      navigator.userAgentData.getHighEntropyValues(["platformVersion"]).then(data => {
        if (system.key === "windows" && data.platformVersion) {
          const build = parseInt(String(data.platformVersion).split(".")[2] || "0", 10);
          const label = build >= 22000 ? "Windows 11" : "Windows 10";
          systemEl.innerHTML = "Определили: <b>" + label + "</b>";
        }
      }).catch(() => {});
    }
  }

  /* Интерактивный пример: готовые пары «было → стало». */
  const EXAMPLES = [
    {
      before: "ghbdtn rfr ltkf",
      after: "Привет, как дела?",
      edits: [
        ["ghbdtn → привет", "другая раскладка"],
        ["rfr → как", "другая раскладка"],
        ["ltkf → дела", "другая раскладка"],
        ["заглавная и запятая", "оформление"],
        ["вопросительный знак", "вопрос"]
      ]
    },
    {
      before: "привет я - дома например яблоки, груши все будет хорошо",
      after: "Привет, я — дома например: яблоки, груши всё будет хорошо",
      edits: [
        ["привет,", "запятая после приветствия"],
        ["- → —", "тире"],
        ["например: яблоки, груши", "двоеточие перед перечислением"],
        ["все → всё", "буква «ё» по смыслу"]
      ]
    },
    {
      before: "ghbdtn? я жду тебя в 18 - пж позвони",
      after: "Привет? Я жду тебя в 18 — пожалуйста, позвони",
      edits: [
        ["ghbdtn → привет", "другая раскладка"],
        ["- → —", "тире"],
        ["пж → пожалуйста", "сокращение"],
        ["я → Я", "заглавная после знака"]
      ]
    }
  ];

  let currentExample = 0;

  function renderExample(index, reveal, animate) {
    const before = el("demo-before");
    if (!before) return;
    const example = EXAMPLES[index];
    const result = el("demo-result");
    const after = el("demo-after");
    const edits = el("demo-edits");
    const counter = el("demo-counter");

    if (counter) counter.textContent = "Пример " + (index + 1) + " из " + EXAMPLES.length;
    before.textContent = example.before;
    if (result) result.hidden = !reveal;
    if (after) {
      after.textContent = reveal ? example.after : "";
      after.classList.remove("just-fixed");
    }
    if (edits) {
      edits.innerHTML = "";
      if (reveal) {
        example.edits.forEach(([what, why]) => {
          const li = document.createElement("li");
          const code = document.createElement("code");
          code.textContent = what;
          const note = document.createElement("span");
          note.className = "why";
          note.textContent = "— " + why;
          li.append(code, note);
          edits.appendChild(li);
        });
      }
    }
    if (reveal && animate && after && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      void after.offsetWidth;
      after.classList.add("just-fixed");
    }
  }

  function initDemo() {
    if (!el("demo-before")) return;
    const run = el("demo-run");
    const next = el("demo-next");
    renderExample(0, false, false);
    if (run) run.addEventListener("click", () => renderExample(currentExample, true, true));
    if (next) next.addEventListener("click", () => {
      currentExample = (currentExample + 1) % EXAMPLES.length;
      renderExample(currentExample, false, false);
    });
  }

  function init() {
    initAutoDownload();
    initDemo();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
