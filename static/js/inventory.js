document.addEventListener("DOMContentLoaded", () => {
    const forms = document.querySelectorAll(".quantity-form");

    forms.forEach((form) => {
        form.addEventListener("submit", async (event) => {
            event.preventDefault();

            const control = form.closest(".quantity-control");
            const valueElement = control.querySelector(".quantity-value");
            const buttons = control.querySelectorAll(".quantity-button");
            const minusButton = control.querySelector(".quantity-minus");

            buttons.forEach((button) => {
                button.disabled = true;
            });

            control.classList.add("is-loading");
            control.classList.remove("is-error");

            try {
                const response = await fetch(form.action, {
                    method: "POST",
                    body: new FormData(form),
                    headers: {
                        "X-Requested-With": "XMLHttpRequest",
                    },
                });

                const data = await response.json();

                if (!response.ok || !data.ok) {
                    throw new Error(
                        data.fehler || "Menge konnte nicht gespeichert werden."
                    );
                }

                valueElement.textContent = data.menge;

                valueElement.classList.remove("is-updated");

                requestAnimationFrame(() => {
                    valueElement.classList.add("is-updated");
                });

                window.setTimeout(() => {
                    valueElement.classList.remove("is-updated");
                }, 500);

                buttons.forEach((button) => {
                    button.disabled = false;
                });

                minusButton.disabled = !data.kann_reduzieren;
            } catch (error) {
                control.classList.add("is-error");

                buttons.forEach((button) => {
                    button.disabled = false;
                });

                window.alert(error.message);
            } finally {
                control.classList.remove("is-loading");
            }
        });
    });
});