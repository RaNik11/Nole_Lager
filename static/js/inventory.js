const initializeInventory = () => {
    const toast = document.querySelector(".inventory-toast");

    const movementModal = document.querySelector(
        "[data-movement-modal]"
    );

    const movementForm = movementModal?.querySelector(
        "[data-movement-form]"
    );

    const movementArticle = movementModal?.querySelector(
        "[data-movement-article]"
    );

    const movementCurrent = movementModal?.querySelector(
        "[data-movement-current]"
    );

    const movementAction = movementModal?.querySelector(
        "[data-movement-action]"
    );

    const movementQuantity = movementModal?.querySelector(
        "[data-movement-quantity]"
    );

    const movementUnit = movementModal?.querySelector(
        "[data-movement-unit]"
    );

    const movementHint = movementModal?.querySelector(
        "[data-movement-hint]"
    );

    const movementProject = movementModal?.querySelector(
        "[data-movement-project]"
    );

    const projectField = movementModal?.querySelector(
        "[data-project-field]"
    );

    const movementNote = movementModal?.querySelector(
        "[data-movement-note]"
    );

    const movementError = movementModal?.querySelector(
        "[data-movement-error]"
    );

    let toastTimer = null;
    let activeArticleId = null;
    let activeTrigger = null;


    const showToast = (
        message,
        isError = false
    ) => {
        if (!toast) {
            return;
        }

        window.clearTimeout(toastTimer);

        toast.textContent = message;

        toast.classList.toggle(
            "is-error",
            isError
        );

        toast.classList.add(
            "is-visible"
        );

        toastTimer = window.setTimeout(
            () => {
                toast.classList.remove(
                    "is-visible"
                );
            },
            isError ? 4200 : 1700
        );
    };


    const formatGermanNumber = (value) => {
        if (
            value === null
            || value === undefined
            || value === ""
        ) {
            return "—";
        }

        const text = String(value).replace(
            ".",
            ","
        );

        if (!text.includes(",")) {
            return text;
        }

        const [
            integerPart,
            decimalPart,
        ] = text.split(",");

        const cleanedDecimals = (
            decimalPart || ""
        ).replace(
            /0+$/,
            ""
        );

        if (!cleanedDecimals) {
            return integerPart;
        }

        return `${integerPart},${cleanedDecimals}`;
    };


    const updateQuantityControls = (
        articleId,
        data
    ) => {
        if (!articleId) {
            return;
        }

        const controls = [
            ...document.querySelectorAll(
                `.quantity-control[data-article-id="${articleId}"]`
            ),
        ];

        controls.forEach((control) => {
            const value = control.querySelector(
                ".quantity-value"
            );

            const minus = control.querySelector(
                ".quantity-minus"
            );

            const plus = control.querySelector(
                ".quantity-plus"
            );

            if (
                value
                && data.menge
            ) {
                value.textContent = data.menge;

                value.classList.remove(
                    "is-updated"
                );

                requestAnimationFrame(() => {
                    value.classList.add(
                        "is-updated"
                    );
                });

                window.setTimeout(() => {
                    value.classList.remove(
                        "is-updated"
                    );
                }, 500);
            }

            if (minus) {
                minus.disabled = (
                    !data.kann_reduzieren
                );
            }

            if (plus) {
                plus.disabled = (
                    data.kann_erhoehen === false
                );
            }
        });
    };


    const updateMovementTriggers = (
        articleId,
        data
    ) => {
        if (
            !articleId
            || !data.menge
        ) {
            return;
        }

        const amountOnly = String(
            data.menge
        )
            .trim()
            .split(/\s+/)[0]
            .replace(",", ".");

        document.querySelectorAll(
            `[data-movement-open][data-article-id="${articleId}"]`
        ).forEach((button) => {
            button.dataset.currentQuantity = (
                amountOnly
            );
        });
    };


    const getArticleControls = (
        articleId
    ) => {
        if (!articleId) {
            return [];
        }

        return [
            ...document.querySelectorAll(
                `.quantity-control[data-article-id="${articleId}"]`
            ),
        ];
    };


    const setControlsBusy = (
        articleId,
        busy
    ) => {
        const controls = getArticleControls(
            articleId
        );

        controls.forEach((control) => {
            control.dataset.busy = (
                busy
                    ? "true"
                    : "false"
            );

            control.classList.toggle(
                "is-loading",
                busy
            );

            if (busy) {
                control.classList.remove(
                    "is-error"
                );
            }
        });

        return controls;
    };


    const bindQuantityForms = (
        root = document
    ) => {
        root.querySelectorAll(
            ".quantity-form"
        ).forEach((form) => {
            if (
                form.dataset.bound === "true"
            ) {
                return;
            }

            form.dataset.bound = "true";

            form.addEventListener(
                "submit",
                async (event) => {
                    event.preventDefault();

                    const sourceControl = (
                        form.closest(
                            ".quantity-control"
                        )
                    );

                    const articleId = (
                        sourceControl
                            ?.dataset
                            .articleId
                    );

                    if (
                        !sourceControl
                        || sourceControl
                            .dataset
                            .busy === "true"
                    ) {
                        return;
                    }

                    const controls = (
                        articleId
                            ? getArticleControls(
                                articleId
                            )
                            : [sourceControl]
                    );

                    if (
                        controls.some(
                            (control) => (
                                control
                                    .dataset
                                    .busy === "true"
                            )
                        )
                    ) {
                        return;
                    }

                    controls.forEach(
                        (control) => {
                            control.dataset.busy = (
                                "true"
                            );

                            control.classList.add(
                                "is-loading"
                            );

                            control.classList.remove(
                                "is-error"
                            );
                        }
                    );

                    /*
                     * Wichtig:
                     * Nur +/- deaktivieren.
                     *
                     * Die "..."-Taste gehört ebenfalls zur Klasse
                     * quantity-button und darf nach einer erfolgreichen
                     * Schnelländerung nicht dauerhaft disabled bleiben.
                     */
                    const quickButtons = controls.flatMap(
                        (control) => [
                            ...control.querySelectorAll(
                                ".quantity-minus, .quantity-plus"
                            ),
                        ]
                    );

                    const previousStates = (
                        quickButtons.map(
                            (button) => (
                                button.disabled
                            )
                        )
                    );

                    quickButtons.forEach(
                        (button) => {
                            button.disabled = true;
                        }
                    );

                    let saved = false;

                    try {
                        const response = await fetch(
                            form.action,
                            {
                                method: "POST",
                                body: new FormData(
                                    form
                                ),
                                credentials: (
                                    "same-origin"
                                ),
                                headers: {
                                    "X-Requested-With": (
                                        "XMLHttpRequest"
                                    ),
                                },
                            }
                        );

                        if (
                            response.status === 401
                        ) {
                            const next = (
                                window.location.pathname
                                + window.location.search
                            );

                            window.location.assign(
                                "/login/?next="
                                + encodeURIComponent(
                                    next
                                )
                            );

                            return;
                        }

                        const contentType = (
                            response.headers.get(
                                "content-type"
                            ) || ""
                        );

                        if (
                            !contentType.includes(
                                "application/json"
                            )
                        ) {
                            throw new Error(
                                "Sitzung oder Anfrage ungültig. "
                                + "Bitte Seite neu laden."
                            );
                        }

                        const data = (
                            await response.json()
                        );

                        if (
                            !response.ok
                            || !data.ok
                        ) {
                            throw new Error(
                                data.fehler
                                || "Menge konnte nicht gespeichert werden."
                            );
                        }

                        /*
                         * Erst alte Button-States wieder freigeben.
                         * Danach setzt updateQuantityControls() Minus/Plus
                         * entsprechend dem neuen Bestand korrekt.
                         */
                        quickButtons.forEach(
                            (
                                button,
                                index
                            ) => {
                                button.disabled = (
                                    previousStates[
                                        index
                                    ]
                                );
                            }
                        );

                        updateQuantityControls(
                            articleId,
                            data
                        );

                        updateMovementTriggers(
                            articleId,
                            data
                        );

                        saved = true;

                        showToast(
                            "Menge gespeichert"
                        );
                    } catch (error) {
                        controls.forEach(
                            (control) => {
                                control.classList.add(
                                    "is-error"
                                );
                            }
                        );

                        showToast(
                            error.message
                            || "Speichern fehlgeschlagen",
                            true
                        );
                    } finally {
                        if (!saved) {
                            quickButtons.forEach(
                                (
                                    button,
                                    index
                                ) => {
                                    button.disabled = (
                                        previousStates[
                                            index
                                        ]
                                    );
                                }
                            );
                        }

                        controls.forEach(
                            (control) => {
                                control.dataset.busy = (
                                    "false"
                                );

                                control.classList.remove(
                                    "is-loading"
                                );
                            }
                        );
                    }
                }
            );
        });
    };


    const clearMovementError = () => {
        if (!movementError) {
            return;
        }

        movementError.hidden = true;
        movementError.textContent = "";
    };


    const showMovementError = (
        message
    ) => {
        if (!movementError) {
            return;
        }

        movementError.textContent = message;
        movementError.hidden = false;
    };


    const updateMovementFields = () => {
        if (
            !movementAction
            || !projectField
            || !movementProject
        ) {
            return;
        }

        const action = (
            movementAction.value
        );

        const needsProject = (
            action === "entnehmen"
            || action === "zurueckgeben"
        );

        projectField.hidden = (
            !needsProject
        );

        movementProject.required = (
            needsProject
        );

        if (!needsProject) {
            movementProject.value = "";
        }

        if (!movementHint) {
            return;
        }

        switch (action) {
            case "korrektur":
                movementHint.textContent = (
                    "Neuen tatsächlichen Gesamtbestand eingeben."
                );
                break;

            case "entnehmen":
                movementHint.textContent = (
                    "Menge eingeben, die aus dem Lager "
                    + "zum Projekt geht."
                );
                break;

            case "zurueckgeben":
                movementHint.textContent = (
                    "Menge eingeben, die vom Projekt "
                    + "ins Lager zurückkommt."
                );
                break;

            case "defekt":
                movementHint.textContent = (
                    "Defekte Menge wird vom verfügbaren "
                    + "Bestand abgezogen."
                );
                break;

            case "schrott":
                movementHint.textContent = (
                    "Verschrottete Menge wird vom "
                    + "Bestand abgezogen."
                );
                break;

            default:
                movementHint.textContent = (
                    "Menge der Lagerbewegung eingeben."
                );
        }
    };


    const openMovementModal = (
        trigger
    ) => {
        if (
            !movementModal
            || !movementForm
        ) {
            return;
        }

        activeTrigger = trigger;

        activeArticleId = (
            trigger.dataset.articleId
            || null
        );

        const articleName = (
            trigger.dataset.articleName
            || "Artikel"
        );

        const currentQuantity = (
            trigger.dataset.currentQuantity
            || ""
        );

        const unit = (
            trigger.dataset.unit
            || ""
        );

        const movementUrl = (
            trigger.dataset.movementUrl
            || ""
        );

        movementForm.action = movementUrl;

        if (movementArticle) {
            movementArticle.textContent = (
                articleName
            );
        }

        if (movementCurrent) {
            movementCurrent.textContent = (
                `${formatGermanNumber(
                    currentQuantity
                )} ${unit}`.trim()
            );
        }

        if (movementUnit) {
            movementUnit.textContent = (
                unit || "—"
            );
        }

        if (movementAction) {
            movementAction.value = "";
        }

        if (movementQuantity) {
            movementQuantity.value = "";
        }

        if (movementProject) {
            movementProject.value = "";
        }

        if (movementNote) {
            movementNote.value = "";
        }

        clearMovementError();
        updateMovementFields();

        movementModal.hidden = false;

        document.body.classList.add(
            "movement-modal-open"
        );

        window.requestAnimationFrame(
            () => {
                movementModal.classList.add(
                    "is-open"
                );
            }
        );

        window.setTimeout(
            () => {
                movementAction?.focus();
            },
            50
        );
    };


    const closeMovementModal = (
        restoreFocus = true
    ) => {
        if (!movementModal) {
            return;
        }

        movementModal.classList.remove(
            "is-open"
        );

        document.body.classList.remove(
            "movement-modal-open"
        );

        window.setTimeout(
            () => {
                movementModal.hidden = true;
            },
            150
        );

        const triggerToFocus = (
            activeTrigger
        );

        activeArticleId = null;
        activeTrigger = null;

        if (restoreFocus) {
            triggerToFocus?.focus();
        }
    };


    const bindMovementButtons = (
        root = document
    ) => {
        root.querySelectorAll(
            "[data-movement-open]"
        ).forEach((button) => {
            if (
                button.dataset
                    .movementBound === "true"
            ) {
                return;
            }

            button.dataset.movementBound = (
                "true"
            );

            button.addEventListener(
                "click",
                () => {
                    openMovementModal(
                        button
                    );
                }
            );
        });
    };


    if (
        movementModal
        && movementForm
    ) {
        movementModal.querySelectorAll(
            "[data-movement-close]"
        ).forEach((button) => {
            button.addEventListener(
                "click",
                () => {
                    closeMovementModal();
                }
            );
        });


        movementAction?.addEventListener(
            "change",
            () => {
                clearMovementError();
                updateMovementFields();
            }
        );


        movementQuantity?.addEventListener(
            "input",
            () => {
                clearMovementError();
            }
        );


        movementProject?.addEventListener(
            "change",
            () => {
                clearMovementError();
            }
        );


        document.addEventListener(
            "keydown",
            (event) => {
                if (
                    event.key === "Escape"
                    && !movementModal.hidden
                ) {
                    closeMovementModal();
                }
            }
        );


        movementForm.addEventListener(
            "submit",
            async (event) => {
                event.preventDefault();

                clearMovementError();

                if (
                    movementForm.dataset.busy
                    === "true"
                ) {
                    return;
                }

                if (!movementAction?.value) {
                    showMovementError(
                        "Bitte eine Aktion auswählen."
                    );

                    movementAction?.focus();

                    return;
                }

                if (
                    !movementQuantity
                        ?.value
                        .trim()
                ) {
                    showMovementError(
                        "Bitte eine Menge eingeben."
                    );

                    movementQuantity?.focus();

                    return;
                }

                const action = (
                    movementAction.value
                );

                if (
                    (
                        action === "entnehmen"
                        || action === "zurueckgeben"
                    )
                    && !movementProject?.value
                ) {
                    showMovementError(
                        "Bitte ein Projekt auswählen."
                    );

                    movementProject?.focus();

                    return;
                }

                /*
                 * ID jetzt fest speichern.
                 *
                 * closeMovementModal() setzt activeArticleId
                 * absichtlich auf null. Der Request benötigt die
                 * ursprüngliche ID aber noch im finally-Block.
                 */
                const submittedArticleId = (
                    activeArticleId
                );

                movementForm.dataset.busy = (
                    "true"
                );

                const submitButton = (
                    movementForm.querySelector(
                        ".movement-submit"
                    )
                );

                if (submitButton) {
                    submitButton.disabled = true;

                    submitButton.textContent = (
                        "Speichern ..."
                    );
                }

                const controls = setControlsBusy(
                    submittedArticleId,
                    true
                );

                /*
                 * Während der Anfrage auch +/- deaktivieren.
                 */
                const quickButtons = (
                    controls.flatMap(
                        (control) => [
                            ...control.querySelectorAll(
                                ".quantity-minus, .quantity-plus"
                            ),
                        ]
                    )
                );

                const previousStates = (
                    quickButtons.map(
                        (button) => (
                            button.disabled
                        )
                    )
                );

                quickButtons.forEach(
                    (button) => {
                        button.disabled = true;
                    }
                );

                let saved = false;

                try {
                    const response = await fetch(
                        movementForm.action,
                        {
                            method: "POST",
                            body: new FormData(
                                movementForm
                            ),
                            credentials: (
                                "same-origin"
                            ),
                            headers: {
                                "X-Requested-With": (
                                    "XMLHttpRequest"
                                ),
                            },
                        }
                    );

                    if (
                        response.status === 401
                    ) {
                        const next = (
                            window.location.pathname
                            + window.location.search
                        );

                        window.location.assign(
                            "/login/?next="
                            + encodeURIComponent(
                                next
                            )
                        );

                        return;
                    }

                    const contentType = (
                        response.headers.get(
                            "content-type"
                        ) || ""
                    );

                    if (
                        !contentType.includes(
                            "application/json"
                        )
                    ) {
                        throw new Error(
                            "Ungültige Serverantwort. "
                            + "Bitte Seite neu laden."
                        );
                    }

                    const data = (
                        await response.json()
                    );

                    if (
                        !response.ok
                        || !data.ok
                    ) {
                        throw new Error(
                            data.fehler
                            || (
                                "Lagerbewegung konnte "
                                + "nicht gespeichert werden."
                            )
                        );
                    }

                    /*
                     * Vor dem Aktualisieren zunächst die alten
                     * disabled-Zustände zurücksetzen.
                     */
                    quickButtons.forEach(
                        (
                            button,
                            index
                        ) => {
                            button.disabled = (
                                previousStates[
                                    index
                                ]
                            );
                        }
                    );

                    updateQuantityControls(
                        submittedArticleId,
                        data
                    );

                    updateMovementTriggers(
                        submittedArticleId,
                        data
                    );

                    saved = true;

                    /*
                     * Kein Focus-Restore auf den Trigger nötig,
                     * weil nach erfolgreicher Änderung direkt
                     * geschlossen wird.
                     */
                    closeMovementModal(
                        false
                    );

                    showToast(
                        "Lagerbewegung gespeichert"
                    );
                } catch (error) {
                    showMovementError(
                        error.message
                        || "Speichern fehlgeschlagen."
                    );
                } finally {
                    movementForm.dataset.busy = (
                        "false"
                    );

                    if (submitButton) {
                        submitButton.disabled = false;

                        submitButton.textContent = (
                            "Speichern"
                        );
                    }

                    if (!saved) {
                        quickButtons.forEach(
                            (
                                button,
                                index
                            ) => {
                                button.disabled = (
                                    previousStates[
                                        index
                                    ]
                                );
                            }
                        );
                    }

                    /*
                     * Wichtig:
                     * submittedArticleId verwenden und NICHT
                     * activeArticleId. Letzteres wurde beim
                     * Schließen des Modals bereits auf null gesetzt.
                     */
                    setControlsBusy(
                        submittedArticleId,
                        false
                    );
                }
            }
        );
    }


    const bindLiveSearch = () => {
        const form = (
            document.querySelector(
                ".inventory-filter"
            )
        );

        const searchInput = (
            form?.querySelector(
                "[data-live-search]"
            )
        );

        if (
            !form
            || !searchInput
        ) {
            return;
        }

        let debounceTimer;
        let activeRequest;

        let lastQuery = (
            searchInput.value.trim()
        );

        const updateResults = async () => {
            const currentQuery = (
                searchInput.value.trim()
            );

            if (
                currentQuery === lastQuery
            ) {
                return;
            }

            lastQuery = currentQuery;

            activeRequest?.abort();

            activeRequest = (
                new AbortController()
            );

            const url = new URL(
                form.action
                || window.location.href
            );

            const params = (
                new URLSearchParams(
                    new FormData(
                        form
                    )
                )
            );

            params.delete(
                "page"
            );

            url.search = (
                params.toString()
            );

            const currentResults = (
                document.querySelector(
                    "#inventory-results"
                )
            );

            currentResults?.classList.add(
                "is-searching"
            );

            currentResults?.setAttribute(
                "aria-busy",
                "true"
            );

            try {
                const response = await fetch(
                    url,
                    {
                        method: "GET",
                        credentials: (
                            "same-origin"
                        ),
                        signal: (
                            activeRequest.signal
                        ),
                        headers: {
                            "X-Requested-With": (
                                "XMLHttpRequest"
                            ),
                            "Accept": (
                                "text/html"
                            ),
                        },
                    }
                );

                if (
                    response.redirected
                    && response.url.includes(
                        "/login/"
                    )
                ) {
                    window.location.assign(
                        response.url
                    );

                    return;
                }

                if (!response.ok) {
                    throw new Error(
                        "Suche konnte nicht geladen werden."
                    );
                }

                const html = (
                    await response.text()
                );

                const documentCopy = (
                    new DOMParser()
                        .parseFromString(
                            html,
                            "text/html"
                        )
                );

                const newResults = (
                    documentCopy.querySelector(
                        "#inventory-results"
                    )
                );

                if (!newResults) {
                    throw new Error(
                        "Suchergebnis ist ungültig."
                    );
                }

                currentResults.replaceWith(
                    newResults
                );

                bindQuantityForms(
                    newResults
                );

                bindMovementButtons(
                    newResults
                );

                window.history.replaceState(
                    {},
                    "",
                    url
                );
            } catch (error) {
                if (
                    error.name
                    !== "AbortError"
                ) {
                    currentResults
                        ?.classList
                        .remove(
                            "is-searching"
                        );

                    currentResults
                        ?.removeAttribute(
                            "aria-busy"
                        );

                    showToast(
                        error.message
                        || "Suche fehlgeschlagen",
                        true
                    );
                }
            }
        };


        searchInput.addEventListener(
            "input",
            () => {
                window.clearTimeout(
                    debounceTimer
                );

                debounceTimer = (
                    window.setTimeout(
                        updateResults,
                        350
                    )
                );
            }
        );


        searchInput.addEventListener(
            "search",
            () => {
                window.clearTimeout(
                    debounceTimer
                );

                updateResults();
            }
        );
    };


    bindQuantityForms();
    bindMovementButtons();
    bindLiveSearch();
};


if (
    document.readyState === "loading"
) {
    document.addEventListener(
        "DOMContentLoaded",
        initializeInventory
    );
} else {
    initializeInventory();
}