const initializeInventory = () => {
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

    const bindQuantityForms = (root = document) => {
        root.querySelectorAll(".quantity-form").forEach((form) => {
            if (form.dataset.bound === "true") return;
            form.dataset.bound = "true";

            form.addEventListener("submit", async (event) => {
                event.preventDefault();

                const sourceControl = form.closest(".quantity-control");
                const articleId = sourceControl?.dataset.articleId;

                if (
                    !sourceControl
                    || sourceControl.dataset.busy === "true"
                ) {
                    return;
                }

                const controls = articleId
                    ? [
                        ...document.querySelectorAll(
                            `.quantity-control[data-article-id="${articleId}"]`
                        ),
                    ]
                    : [sourceControl];

                if (
                    controls.some(
                        (control) =>
                            control.dataset.busy === "true"
                    )
                ) {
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

                const previousStates = buttons.map(
                    (button) => button.disabled
                );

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
                        const next =
                            window.location.pathname
                            + window.location.search;

                        window.location.assign(
                            `/login/?next=${encodeURIComponent(next)}`
                        );

                        return;
                    }

                    const contentType =
                        response.headers.get("content-type") || "";

                    if (
                        !contentType.includes("application/json")
                    ) {
                        throw new Error(
                            "Sitzung oder Anfrage ungültig. "
                            + "Bitte Seite neu laden."
                        );
                    }

                    const data = await response.json();

                    if (!response.ok || !data.ok) {
                        throw new Error(
                            data.fehler
                            || "Menge konnte nicht gespeichert werden."
                        );
                    }

                    controls.forEach((control) => {
                        const value =
                            control.querySelector(
                                ".quantity-value"
                            );

                        const minus =
                            control.querySelector(
                                ".quantity-minus"
                            );

                        const plus =
                            control.querySelector(
                                ".quantity-plus"
                            );

                        if (value) {
                            value.textContent = data.menge;
                            value.classList.remove("is-updated");

                            requestAnimationFrame(() => {
                                value.classList.add("is-updated");
                            });

                            window.setTimeout(() => {
                                value.classList.remove(
                                    "is-updated"
                                );
                            }, 500);
                        }

                        if (minus) {
                            minus.disabled =
                                !data.kann_reduzieren;
                        }

                        if (plus) {
                            plus.disabled =
                                data.kann_erhoehen === false;
                        }
                    });

                    saved = true;
                    showToast("Menge gespeichert");
                } catch (error) {
                    controls.forEach((control) => {
                        control.classList.add("is-error");
                    });

                    showToast(
                        error.message || "Speichern fehlgeschlagen",
                        true
                    );
                } finally {
                    if (!saved) {
                        buttons.forEach((button, index) => {
                            button.disabled =
                                previousStates[index];
                        });
                    }

                    controls.forEach((control) => {
                        control.dataset.busy = "false";
                        control.classList.remove("is-loading");
                    });
                }
            });
        });
    };

    const bindLiveSearch = () => {
        const form =
            document.querySelector(".inventory-filter");

        const searchInput =
            form?.querySelector("[data-live-search]");

        if (!form || !searchInput) return;

        let debounceTimer;
        let activeRequest;
        let lastQuery = searchInput.value.trim();

        const updateResults = async () => {
            const currentQuery = searchInput.value.trim();

            if (currentQuery === lastQuery) return;

            lastQuery = currentQuery;

            activeRequest?.abort();
            activeRequest = new AbortController();

            const url = new URL(
                form.action || window.location.href
            );

            const params = new URLSearchParams(
                new FormData(form)
            );

            params.delete("page");
            url.search = params.toString();

            const currentResults =
                document.querySelector(
                    "#inventory-results"
                );

            currentResults?.classList.add("is-searching");

            currentResults?.setAttribute(
                "aria-busy",
                "true"
            );

            try {
                const response = await fetch(url, {
                    method: "GET",
                    credentials: "same-origin",
                    signal: activeRequest.signal,
                    headers: {
                        "X-Requested-With": "XMLHttpRequest",
                        "Accept": "text/html",
                    },
                });

                if (
                    response.redirected
                    && response.url.includes("/login/")
                ) {
                    window.location.assign(response.url);
                    return;
                }

                if (!response.ok) {
                    throw new Error(
                        "Suche konnte nicht geladen werden."
                    );
                }

                const html = await response.text();

                const documentCopy =
                    new DOMParser().parseFromString(
                        html,
                        "text/html"
                    );

                const newResults =
                    documentCopy.querySelector(
                        "#inventory-results"
                    );

                if (!newResults) {
                    throw new Error(
                        "Suchergebnis ist ungültig."
                    );
                }

                currentResults.replaceWith(newResults);
                bindQuantityForms(newResults);

                window.history.replaceState(
                    {},
                    "",
                    url
                );
            } catch (error) {
                if (error.name !== "AbortError") {
                    currentResults?.classList.remove(
                        "is-searching"
                    );

                    currentResults?.removeAttribute(
                        "aria-busy"
                    );

                    showToast(
                        error.message || "Suche fehlgeschlagen",
                        true
                    );
                }
            }
        };

        searchInput.addEventListener("input", () => {
            window.clearTimeout(debounceTimer);

            debounceTimer = window.setTimeout(
                updateResults,
                350
            );
        });

        searchInput.addEventListener("search", () => {
            window.clearTimeout(debounceTimer);
            updateResults();
        });
    };

    bindQuantityForms();
    bindLiveSearch();
};

if (document.readyState === "loading") {
    document.addEventListener(
        "DOMContentLoaded",
        initializeInventory
    );
} else {
    initializeInventory();
}