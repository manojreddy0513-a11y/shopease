/**
 * ShopEase interactive frontend helpers
 */

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

function showShopEaseToast(message, type = 'primary') {
    let container = document.getElementById('se-toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'se-toast-container';
        container.className = 'toast-container position-fixed bottom-0 end-0 p-3';
        container.style.zIndex = '1080';
        document.body.appendChild(container);
    }

    const bgMap = {
        success: 'text-bg-success',
        danger: 'text-bg-danger',
        warning: 'text-bg-warning',
        primary: 'text-bg-primary',
        info: 'text-bg-info'
    };
    const toastEl = document.createElement('div');
    toastEl.className = `toast align-items-center ${bgMap[type] || 'text-bg-primary'} border-0 shadow`;
    toastEl.setAttribute('role', 'alert');
    toastEl.innerHTML = `
        <div class="d-flex">
            <div class="toast-body fw-medium"></div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
    `;
    toastEl.querySelector('.toast-body').textContent = message;
    container.appendChild(toastEl);

    const toast = new bootstrap.Toast(toastEl, { delay: 3200 });
    toast.show();
    toastEl.addEventListener('hidden.bs.toast', () => toastEl.remove());
}

document.addEventListener('DOMContentLoaded', () => {
    // Auto-dismiss flash alerts after 5 seconds
    document.querySelectorAll('.alert.se-auto-dismiss').forEach((alertEl) => {
        setTimeout(() => {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
            bsAlert.close();
        }, 5000);
    });

    // Wishlist AJAX toggle buttons
    document.querySelectorAll('[data-wishlist-toggle]').forEach((btn) => {
        btn.addEventListener('click', async (e) => {
            e.preventDefault();
            const url = btn.getAttribute('data-wishlist-url');
            if (!url) return;

            try {
                const resp = await fetch(url, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': getCookie('csrftoken'),
                        'X-Requested-With': 'XMLHttpRequest',
                    },
                });
                if (resp.status === 401) {
                    const data = await resp.json();
                    window.location.href = data.login_url || '/accounts/login/';
                    return;
                }
                const data = await resp.json();
                if (data.status === 'ok') {
                    const icon = btn.querySelector('i');
                    if (data.in_wishlist) {
                        btn.classList.add('active');
                        if (icon) {
                            icon.classList.remove('fa-regular');
                            icon.classList.add('fa-solid');
                        }
                    } else {
                        btn.classList.remove('active');
                        if (icon) {
                            icon.classList.remove('fa-solid');
                            icon.classList.add('fa-regular');
                        }
                    }
                    const badge = document.getElementById('nav-wishlist-count');
                    if (badge && typeof data.wishlist_count !== 'undefined') {
                        badge.textContent = data.wishlist_count;
                        badge.classList.toggle('d-none', data.wishlist_count === 0);
                    }
                    showShopEaseToast(data.message, data.in_wishlist ? 'success' : 'info');
                }
            } catch (err) {
                console.error(err);
                showShopEaseToast('Could not update wishlist. Please try again.', 'danger');
            }
        });
    });

    // AJAX Quick Add to Cart forms
    document.querySelectorAll('form[data-ajax-cart-add]').forEach((form) => {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const url = form.getAttribute('action');
            const formData = new FormData(form);
            try {
                const resp = await fetch(url, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': getCookie('csrftoken'),
                        'X-Requested-With': 'XMLHttpRequest',
                    },
                    body: formData,
                });
                const data = await resp.json();
                if (resp.ok && data.status === 'ok') {
                    const cartBadge = document.getElementById('nav-cart-count');
                    if (cartBadge && typeof data.cart_item_count !== 'undefined') {
                        cartBadge.textContent = data.cart_item_count;
                        cartBadge.classList.toggle('d-none', data.cart_item_count === 0);
                    }
                    showShopEaseToast(data.message, 'success');
                } else {
                    showShopEaseToast(data.message || 'Could not add item to cart.', 'warning');
                }
            } catch (err) {
                form.submit();
            }
        });
    });
});
