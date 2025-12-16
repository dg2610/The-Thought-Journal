// Autumn Leaves Blog JavaScript

document.addEventListener('DOMContentLoaded', function () {
    initializeBootstrap();
    addScrollAnimations();
    initializeLikeButtons();
    initializeReadingProgress();
    initializeNewsletter();
    addLeafEffect();
    initializePasswordRules();
});

function initializeBootstrap() {
    document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(el => {
        new bootstrap.Tooltip(el);
    });

    document.querySelectorAll('[data-bs-toggle="popover"]').forEach(el => {
        new bootstrap.Popover(el);
    });
}

function addScrollAnimations() {
    const observer = new IntersectionObserver(entries => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate-in');
            }
        });
    }, { threshold: 0.1, rootMargin: '0px 0px -50px 0px' });

    document.querySelectorAll('.fade-in-up').forEach(el => observer.observe(el));
}

function initializeLikeButtons() {
    document.querySelectorAll('#likeBtn').forEach(btn => {
        btn.addEventListener('click', async function () {
            const postId = this.dataset.postId;
            const likeIcon = this.querySelector('i');
            const likeCount = document.getElementById('likeCount');
            if (!postId) return;

            const originalHTML = this.innerHTML;
            this.innerHTML = '<span class="loading"></span>';
            this.disabled = true;

            try {
                const response = await fetch(`/like/${postId}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' }
                });

                const data = await response.json();
                if (likeCount) likeCount.textContent = data.likes;

                if (data.liked) {
                    likeIcon.classList.replace('far', 'fas');
                    this.style.background = 'var(--crimson)';
                    likeIcon.style.color = 'white';
                } else {
                    likeIcon.classList.replace('fas', 'far');
                    this.style.background = 'white';
                    likeIcon.style.color = 'var(--crimson)';
                }
            } catch (err) {
                console.error(err);
            } finally {
                this.innerHTML = originalHTML;
                this.disabled = false;
            }
        });
    });
}

function initializeReadingProgress() {
    const articleContent = document.querySelector('.article-content');
    if (!articleContent) return;

    window.addEventListener('scroll', function () {
        const scrolled =
            (document.documentElement.scrollTop /
                (document.documentElement.scrollHeight - document.documentElement.clientHeight)) * 100;

        const bar = document.getElementById('readingProgress');
        if (bar) bar.style.width = scrolled + '%';
    });
}

function initializeNewsletter() {
    const form = document.querySelector('form[action*="newsletter"]');
    if (!form) return;

    form.addEventListener('submit', function (e) {
        e.preventDefault();
        const btn = this.querySelector('button[type="submit"]');
        const originalText = btn.innerHTML;

        btn.innerHTML = '<span class="loading"></span> Subscribing...';
        btn.disabled = true;

        setTimeout(() => {
            btn.innerHTML = '<i class="fas fa-check me-2"></i> Subscribed!';
            btn.classList.replace('btn-primary', 'btn-success');

            setTimeout(() => {
                btn.innerHTML = originalText;
                btn.disabled = false;
                btn.classList.replace('btn-success', 'btn-primary');
                this.reset();
            }, 3000);
        }, 1500);
    });
}

function addLeafEffect() {
    document.addEventListener('click', function (e) {
        if (e.target.closest('.card, .btn-primary, .article-content')) {
            const leaf = document.createElement('div');
            leaf.className = 'leaf-fall';
            leaf.style.cssText = `
                position: fixed;
                left: ${e.clientX}px;
                top: ${e.clientY}px;
                z-index: 9999;
                pointer-events: none;
            `;

            const colors = ['var(--crimson)', 'var(--rust)', 'var(--amber)', 'var(--sage)'];
            const color = colors[Math.floor(Math.random() * colors.length)];
            leaf.innerHTML = `<i class="fas fa-leaf" style="color:${color};font-size:${Math.random() * 20 + 10}px"></i>`;

            document.body.appendChild(leaf);

            const duration = Math.random() * 3000 + 2000;
            leaf.style.transition = `all ${duration}ms ease-out`;
            leaf.style.transform = `translateY(${window.innerHeight}px) rotate(${Math.random() * 360}deg)`;
            leaf.style.opacity = '0';

            setTimeout(() => leaf.remove(), duration);
        }
    });
}

/* -------------------------------
   Password + Confirm Match Logic
-------------------------------- */
function initializePasswordRules() {
    const passwordInput = document.getElementById('password');
    const confirmInput = document.getElementById('confirm_password');
    const submitBtn = document.querySelector('input[type="submit"]');
    const matchText = document.getElementById('confirmMatch');

    if (!passwordInput || !confirmInput || !submitBtn) return;

    const rules = {
        length: document.getElementById('rule-length'),
        upper: document.getElementById('rule-upper'),
        lower: document.getElementById('rule-lower'),
        number: document.getElementById('rule-number'),
        special: document.getElementById('rule-special'),
    };

    submitBtn.disabled = true;

    function validate() {
        const val = passwordInput.value;

        const checks = {
            length: val.length >= 8,
            upper: /[A-Z]/.test(val),
            lower: /[a-z]/.test(val),
            number: /\d/.test(val),
            special: /[!@#$%^&*(),.?":{}|<>]/.test(val),
        };

        let rulesValid = true;

        for (const key in checks) {
            if (checks[key]) {
                rules[key].style.color = 'green';
            } else {
                rules[key].style.color = '#b00020';
                rulesValid = false;
            }
        }

        let matchValid = false;

        if (confirmInput.value) {
            matchText.style.display = 'block';
            if (confirmInput.value === val) {
                matchText.textContent = 'Passwords match';
                matchText.style.color = 'green';
                matchValid = true;
            } else {
                matchText.textContent = 'Passwords do not match';
                matchText.style.color = '#b00020';
            }
        } else {
            matchText.style.display = 'none';
        }

        submitBtn.disabled = !(rulesValid && matchValid);
    }

    passwordInput.addEventListener('input', validate);
    confirmInput.addEventListener('input', validate);
}

// Share + Toast unchanged
window.shareArticle = function () {
    const title = document.title;
    const url = window.location.href;

    if (navigator.share) {
        navigator.share({ title, text: `Check out this article: ${title}`, url });
    } else {
        navigator.clipboard.writeText(`${title}\n${url}`)
            .then(() => showToast('Link copied to clipboard!', 'success'));
    }
};

window.showToast = function (message, type = 'info') {
    const container = document.getElementById('toast-container') || createToastContainer();
    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${type} border-0`;
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>`;
    container.appendChild(toast);
    new bootstrap.Toast(toast, { delay: 5000 }).show();
};

function createToastContainer() {
    const c = document.createElement('div');
    c.id = 'toast-container';
    c.className = 'toast-container position-fixed bottom-0 end-0 p-3';
    document.body.appendChild(c);
    return c;
}
