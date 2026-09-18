document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.quantity-form').forEach(form => {
        form.addEventListener('submit', async event => {
            event.preventDefault();
            const control = form.closest('.quantity-control');
            if (control.dataset.busy === 'true') return;
            control.dataset.busy = 'true';
            const buttons = [...control.querySelectorAll('.quantity-button')];
            const previous = buttons.map(button => button.disabled);
            buttons.forEach(button => { button.disabled = true; });
            control.classList.add('is-loading');
            control.classList.remove('is-error');
            let saved = false;
            try {
                const response = await fetch(form.action, {
                    method: 'POST', body: new FormData(form), credentials: 'same-origin',
                    headers: {'X-Requested-With': 'XMLHttpRequest'},
                });
                if (response.status === 401) {
                    window.location.assign('/login/?next=' + encodeURIComponent(window.location.pathname + window.location.search));
                    return;
                }
                if (!response.headers.get('content-type')?.includes('application/json')) {
                    throw new Error('Sitzung oder Anfrage ungültig. Bitte Seite neu laden.');
                }
                const data = await response.json();
                if (!response.ok || !data.ok) throw new Error(data.fehler || 'Speichern fehlgeschlagen.');
                const value = control.querySelector('.quantity-value');
                value.textContent = data.menge;
                value.classList.add('is-updated');
                window.setTimeout(() => value.classList.remove('is-updated'), 500);
                control.querySelector('.quantity-minus').disabled = !data.kann_reduzieren;
                control.querySelector('.quantity-plus').disabled = !data.kann_erhoehen;
                saved = true;
            } catch (error) {
                control.classList.add('is-error');
                window.alert(error.message + '\nBei Verbindungsproblemen zuerst die Seite aktualisieren, um den gespeicherten Bestand zu prüfen.');
            } finally {
                if (!saved) buttons.forEach((button, index) => { button.disabled = previous[index]; });
                control.dataset.busy = 'false';
                control.classList.remove('is-loading');
            }
        });
    });
});
