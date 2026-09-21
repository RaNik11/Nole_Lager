document.addEventListener("DOMContentLoaded", () => {
    const toast = document.querySelector(".inventory-toast");
    let toastTimer;

    const showToast = (message, isError = false) => {
        if (!toast) return;

        window.clearTimeout(toastTimer);
        toast.textContent = message;
        toast.classList.toggle("is-error", isError);
        toast.classList.add("is-visible");

        toastTimer = window.setTimeout(() => {
            toast.classList.remove("is-visible");
        }, isError ? 4200 : 1700);
    };

    document.querySelectorAll(".quantity-form").forEach((form) => {
        form.addEventListener("submit", async (event) => {
            event.preventDefault();

            const sourceControl = form.closest(".quantity-control");
            const articleId = sourceControl?.dataset.articleId;

            if (!sourceControl || sourceControl.dataset.busy === "true") {
                return;
            }

            const controls = articleId
                ? [...document.querySelectorAll(
                    `.quantity-control[data-article-id="${articleId}"]`
                )]
                : [sourceControl];

            if (controls.some((control) => control.dataset.busy === "true")) {
                return;
            }

            controls.forEach((control) => {
                control.dataset.busy = "true";
                control.classList.add("is-loading");
                control.classList.remove("is-error");
            });

            const buttons = controls.flatMap((control) => [
                ...control.querySelectorAll(".quantity-button"),
            ]);
            const previousButtonStates = buttons.map((button) => button.disabled);

            buttons.forEach((button) => {
                button.disabled = true;
            });

            let saved = false;

            try {
                const response = await fetch(form.action, {
                    method: "POST",
                    body: new FormData(form),
                    credentials: "same-origin",
                    headers: {
                        "X-Requested-With": "XMLHttpRequest",
                    },
                });

                if (response.status === 401) {
                    const next = window.location.pathname + window.location.search;
                    window.location.assign(
                        `/login/?next=${encodeURIComponent(next)}`
                    );
                    return;
                }

                const contentType = response.headers.get("content-type") || "";

                if (!contentType.includes("application/json")) {
                    throw new Error(
                        "Sitzung oder Anfrage ungültig. Bitte Seite neu laden."
                    );
                }

                const data = await response.json();

                if (!response.ok || !data.ok) {
                    throw new Error(
                        data.fehler || "Menge konnte nicht gespeichert werden."
                    );
                }

                controls.forEach((control) => {
                    const value = control.querySelector(".quantity-value");
                    const minus = control.querySelector(".quantity-minus");
                    const plus = control.querySelector(".quantity-plus");

                    if (value) {
                        value.textContent = data.menge;
                        value.classList.remove("is-updated");

                        requestAnimationFrame(() => {
                            value.classList.add("is-updated");
                        });

                        window.setTimeout(() => {
                            value.classList.remove("is-updated");
                        }, 500);
                    }

                    if (minus) {
                        minus.disabled = !data.kann_reduzieren;
                    }

                    if (plus) {
                        plus.disabled = data.kann_erhoehen === false;
                    }
                });

                saved = true;
                showToast("Menge gespeichert");
            } catch (error) {
                controls.forEach((control) => {
                    control.classList.add("is-error");
                });

                showToast(error.message || "Speichern fehlgeschlagen", true);
            } finally {
                if (!saved) {
                    buttons.forEach((button, index) => {
                        button.disabled = previousButtonStates[index];
                    });
                }

                controls.forEach((control) => {
                    control.dataset.busy = "false";
                    control.classList.remove("is-loading");
                });
            }
        });
    });
});
