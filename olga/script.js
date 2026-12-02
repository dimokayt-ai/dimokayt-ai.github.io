(() => {
  "use strict";

  const burger = document.getElementById("burger");
  const mobileMenu = document.getElementById("mobileMenu");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- Мобильное меню ---------- */

  const openMenu = () => {
    if (!burger || !mobileMenu) return;
    mobileMenu.hidden = false;
    requestAnimationFrame(() => mobileMenu.classList.add("is-open"));
    burger.classList.add("is-open");
    burger.setAttribute("aria-expanded", "true");
    burger.setAttribute("aria-label", "Закрыть меню");
    document.body.classList.add("is-locked");
  };

  const closeMenu = () => {
    if (!burger || !mobileMenu || mobileMenu.hidden) return;
    mobileMenu.classList.remove("is-open");
    burger.classList.remove("is-open");
    burger.setAttribute("aria-expanded", "false");
    burger.setAttribute("aria-label", "Открыть меню");
    document.body.classList.remove("is-locked");
    window.setTimeout(() => { mobileMenu.hidden = true; }, 320);
  };

  if (burger && mobileMenu) {
    burger.addEventListener("click", () => {
      if (mobileMenu.classList.contains("is-open")) closeMenu();
      else openMenu();
    });

    mobileMenu.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", closeMenu);
    });

    window.addEventListener("resize", () => {
      if (window.innerWidth > 960) closeMenu();
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeMenu();
    });
  }

  /* ---------- Появление блоков ---------- */

  const revealItems = document.querySelectorAll(".reveal");

  if ("IntersectionObserver" in window && !reduceMotion) {
    const revealObserver = new IntersectionObserver(
      (entries, observer) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -6% 0px" }
    );

    revealItems.forEach((item) => revealObserver.observe(item));
  } else {
    revealItems.forEach((item) => item.classList.add("is-visible"));
  }

  /* ---------- Активный пункт меню ---------- */

  const sections = [...document.querySelectorAll("main section[id]")];
  const navLinks = [...document.querySelectorAll(".header-nav a")];

  if ("IntersectionObserver" in window && sections.length && navLinks.length) {
    const sectionObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const id = entry.target.id;
          navLinks.forEach((link) => {
            link.classList.toggle("is-active", link.getAttribute("href") === `#${id}`);
          });
        });
      },
      { rootMargin: "-40% 0px -55% 0px", threshold: 0 }
    );

    sections.forEach((section) => sectionObserver.observe(section));
  }

  /* ---------- FAQ: открыт только один вопрос ---------- */

  const faqItems = document.querySelectorAll(".faq-item");
  faqItems.forEach((item) => {
    item.addEventListener("toggle", () => {
      if (!item.open) return;
      faqItems.forEach((other) => {
        if (other !== item) other.open = false;
      });
    });
  });

  /* ---------- Галерея и лайтбокс ---------- */

  const galleryItems = [...document.querySelectorAll("#galleryGrid .gallery__item")];
  const lightbox = document.getElementById("lightbox");
  const lightboxImage = document.getElementById("lightboxImage");
  const lightboxCaption = document.getElementById("lightboxCaption");
  const lightboxClose = lightbox?.querySelector(".lightbox__close");
  const lightboxPrev = lightbox?.querySelector(".lightbox__nav--prev");
  const lightboxNext = lightbox?.querySelector(".lightbox__nav--next");
  const PLACEHOLDER = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";

  let currentPhoto = 0;
  let lastFocused = null;

  const showPhoto = (index) => {
    if (!galleryItems.length) return;
    currentPhoto = (index + galleryItems.length) % galleryItems.length;
    const item = galleryItems[currentPhoto];
    const image = item.querySelector("img");

    lightboxImage.src = item.getAttribute("data-full") || image.src;
    lightboxImage.alt = image.alt;
    lightboxCaption.textContent = image.alt;
  };

  const openLightbox = (index) => {
    if (!lightbox) return;
    lastFocused = document.activeElement;
    showPhoto(index);
    lightbox.hidden = false;
    document.body.classList.add("is-locked");
    lightboxClose?.focus();
  };

  const closeLightbox = () => {
    if (!lightbox) return;
    lightbox.hidden = true;
    lightboxImage.src = PLACEHOLDER;
    document.body.classList.remove("is-locked");
    if (lastFocused) lastFocused.focus();
  };

  if (lightbox && galleryItems.length) {
    galleryItems.forEach((item, index) => {
      item.addEventListener("click", () => openLightbox(index));
    });

    lightboxClose?.addEventListener("click", closeLightbox);
    lightboxPrev?.addEventListener("click", () => showPhoto(currentPhoto - 1));
    lightboxNext?.addEventListener("click", () => showPhoto(currentPhoto + 1));

    lightbox.addEventListener("click", (event) => {
      if (event.target === lightbox) closeLightbox();
    });

    document.addEventListener("keydown", (event) => {
      if (lightbox.hidden) return;
      if (event.key === "Escape") closeLightbox();
      if (event.key === "ArrowLeft") showPhoto(currentPhoto - 1);
      if (event.key === "ArrowRight") showPhoto(currentPhoto + 1);
    });
  }

  /* ---------- Форма заявки → WhatsApp ---------- */
  const form = document.getElementById("orderForm");
  const status = document.getElementById("formStatus");
  const whatsappNumber = "79530539632";

  const setError = (message) => {
    if (!status) return;
    status.textContent = message;
    status.classList.add("is-error");
  };

  const clearError = () => {
    if (!status) return;
    status.textContent = "";
    status.classList.remove("is-error");
  };

  if (form) {
    const nameInput = form.elements.namedItem("name");
    const phoneInput = form.elements.namedItem("phone");
    const consentInput = form.elements.namedItem("consent");

    [nameInput, phoneInput, consentInput].forEach((input) => {
      input?.addEventListener("input", () => {
        input.removeAttribute("aria-invalid");
        clearError();
      });
    });

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      clearError();

      const name = String(nameInput?.value || "").trim();
      const phone = String(phoneInput?.value || "").trim();
      const digits = phone.replace(/\D/g, "");
      const message = String(form.elements.namedItem("message")?.value || "").trim();

      let firstInvalid = null;

      if (name.length < 2) {
        firstInvalid = nameInput;
        nameInput?.setAttribute("aria-invalid", "true");
      } else if (digits.length < 10) {
        firstInvalid = phoneInput;
        phoneInput?.setAttribute("aria-invalid", "true");
      } else if (!consentInput?.checked) {
        firstInvalid = consentInput;
      }

      if (firstInvalid) {
        setError("Проверьте, пожалуйста, имя, телефон и согласие на обработку данных.");
        firstInvalid.focus();
        return;
      }

      const lines = [
        "Здравствуйте, Ольга! Хочу заказать десерт.",
        `Имя: ${name}`,
        `Телефон: ${phone}`,
      ];

      if (message) lines.push(`Пожелания: ${message}`);

      const url = `https://wa.me/${whatsappNumber}?text=${encodeURIComponent(lines.join("\n"))}`;
      window.open(url, "_blank", "noopener");

      if (status) {
        status.textContent = "Открываю WhatsApp — останется только отправить сообщение.";
        status.classList.remove("is-error");
      }
    });
  }

  /* ---------- Бежевый 3D-фон на three.js (CDN, без установки) ---------- */

  initBg3D();

  async function initBg3D() {
    if (reduceMotion) return;

    const sources = [
      new URL("vendor/three.module.js", document.baseURI).href,
      "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
      "https://unpkg.com/three@0.160.0/build/three.module.js",
    ];

    let THREE = null;
    for (const src of sources) {
      try { THREE = await import(src); break; } catch (err) { /* следующий источник */ }
    }
    if (!THREE) return;

    try {
      const canvas = document.createElement("canvas");
      canvas.id = "bg3d";
      canvas.setAttribute("aria-hidden", "true");
      document.body.prepend(canvas);

      const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
      renderer.setClearColor(0x000000, 0);
      const narrow = window.innerWidth < 720;
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, narrow ? 1.5 : 1.75));
      renderer.setSize(window.innerWidth, window.innerHeight);

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(46, window.innerWidth / window.innerHeight, 0.1, 80);
      camera.position.set(0, 0, 11);

      // «Шёлк»: волнистая ткань во весь экран, нежный беж
      const uniforms = {
        uTime: { value: 0 },
        uTop: { value: new THREE.Color(0xfbf7ee) },
        uBottom: { value: new THREE.Color(0xefe3cf) },
        uHi: { value: new THREE.Color(0xfffef8) },
        uLo: { value: new THREE.Color(0xe4d5bc) },
      };

      const silk = new THREE.Mesh(
        new THREE.PlaneGeometry(44, 22, 160, 90),
        new THREE.ShaderMaterial({
          uniforms,
          vertexShader: [
            "uniform float uTime;",
            "varying vec2 vUv;",
            "varying float vElev;",
            "void main() {",
            "  vUv = uv;",
            "  vec3 pos = position;",
            "  float e =",
            "      sin(pos.x * 0.42 + uTime * 0.28) * 0.55",
            "    + sin(pos.y * 0.58 - uTime * 0.18) * 0.42",
            "    + sin((pos.x + pos.y) * 0.24 + uTime * 0.11) * 0.68",
            "    + sin(pos.x * 0.9 - pos.y * 0.5 + uTime * 0.4) * 0.22;",
            "  pos.z += e;",
            "  vElev = e;",
            "  gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);",
            "}",
          ].join("\n"),
          fragmentShader: [
            "uniform vec3 uTop;",
            "uniform vec3 uBottom;",
            "uniform vec3 uHi;",
            "uniform vec3 uLo;",
            "varying vec2 vUv;",
            "varying float vElev;",
            "void main() {",
            "  vec3 col = mix(uTop, uBottom, vUv.y);",
            "  float t = smoothstep(-1.3, 1.3, vElev);",
            "  col = mix(col, uLo, (1.0 - t) * 0.28);",
            "  col = mix(col, uHi, smoothstep(0.5, 1.25, vElev) * 0.35);",
            "  float d = length(vUv - vec2(0.5, 0.44));",
            "  col = mix(col, uLo, smoothstep(0.55, 0.98, d) * 0.14);",
            "  gl_FragColor = vec4(col, 1.0);",
            "}",
          ].join("\n"),
        })
      );
      silk.position.set(0, 0, -7);
      scene.add(silk);

      let targetX = 0;
      let targetY = 0;
      window.addEventListener("pointermove", (event) => {
        targetX = (event.clientX / window.innerWidth - 0.5) * 0.9;
        targetY = -(event.clientY / window.innerHeight - 0.5) * 0.55;
      }, { passive: true });

      window.addEventListener("resize", () => {
        camera.aspect = window.innerWidth / window.innerHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(window.innerWidth, window.innerHeight);
      });

      const clock = new THREE.Clock();
      let prev = 0;
      let raf = 0;

      const tick = () => {
        const t = clock.getElapsedTime();
        const dt = Math.min(t - prev, 0.05);
        prev = t;
        uniforms.uTime.value = t;
        camera.position.x += (targetX - camera.position.x) * 0.04;
        camera.position.y += (targetY - camera.position.y) * 0.04;
        camera.lookAt(0, 0, -7);
        renderer.render(scene, camera);
        raf = requestAnimationFrame(tick);
      };

      raf = requestAnimationFrame(tick);

      document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
          cancelAnimationFrame(raf);
          raf = 0;
        } else if (!raf) {
          clock.getDelta();
          raf = requestAnimationFrame(tick);
        }
      });
    } catch (err) {
      /* WebGL недоступен — остаётся ровный бежевый фон */
    }
  }
})();
