// App State Management
const State = {
    token: localStorage.getItem('token') || null,
    user: JSON.parse(localStorage.getItem('user')) || null,
    activeView: 'marketplace-view',
    listings: [],
    searchDebounceTimer: null,
    currentPage: 1,
    currentSort: 'created_at',
    currentOrder: 'desc'
};

// Category to Gradient Map for Beautiful Placeholders
const categoryGradients = {
    'Electronics': 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%)',
    'Books': 'linear-gradient(135deg, #180828 0%, #3b0764 100%)',
    'Clothing': 'linear-gradient(135deg, #022c22 0%, #115e59 100%)',
    'Furniture': 'linear-gradient(135deg, #2e1065 0%, #581c87 100%)',
    'Sports': 'linear-gradient(135deg, #422006 0%, #713f12 100%)',
    'Home & Kitchen': 'linear-gradient(135deg, #062f4f 0%, #202b38 100%)',
    'Others': 'linear-gradient(135deg, #1c1917 0%, #44403c 100%)'
};

const categoryIcons = {
    'Electronics': 'fa-laptop-code',
    'Books': 'fa-book-open',
    'Clothing': 'fa-shirt',
    'Furniture': 'fa-couch',
    'Sports': 'fa-volleyball',
    'Home & Kitchen': 'fa-kitchen-set',
    'Others': 'fa-box'
};

// ----------------- TOAST SYSTEM -----------------
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type === 'error' ? 'toast-error' : type === 'warning' ? 'toast-warning' : ''}`;
    
    toast.innerHTML = `
        <span>${message}</span>
        <button class="toast-close">&times;</button>
    `;
    
    container.appendChild(toast);
    
    // Auto dismiss after 4 seconds
    const timer = setTimeout(() => {
        toast.style.animation = 'toastIn 0.3s reverse forwards';
        toast.addEventListener('animationend', () => toast.remove());
    }, 4000);
    
    toast.querySelector('.toast-close').addEventListener('click', () => {
        clearTimeout(timer);
        toast.remove();
    });
}

// ----------------- API CALL HELPERS -----------------
async function apiCall(endpoint, method = 'GET', body = null) {
    const headers = {
        'Content-Type': 'application/json'
    };
    
    if (State.token) {
        headers['Authorization'] = `Bearer ${State.token}`;
    }
    
    const config = {
        method,
        headers
    };
    
    if (body) {
        config.body = JSON.stringify(body);
    }
    
    try {
        const response = await fetch(endpoint, config);
        const data = await response.json();
        
        if (!response.ok) {
            // Check for authentication expiration
            if (response.status === 401 && (data.message.includes('expired') || data.message.includes('invalid'))) {
                logoutUser();
                showToast('Session expired. Please log in again.', 'warning');
            }
            throw new Error(data.message || 'Something went wrong.');
        }
        
        return data;
    } catch (error) {
        console.error(`API Error on ${endpoint}:`, error);
        throw error;
    }
}

// ----------------- NAVIGATION & VIEWS -----------------
function showView(viewId) {
    const views = ['marketplace-view', 'login-view', 'register-view', 'profile-view'];
    views.forEach(v => {
        const el = document.getElementById(v);
        if (v === viewId) {
            el.classList.remove('hidden');
            State.activeView = viewId;
        } else {
            el.classList.add('hidden');
        }
    });
    
    // Clear global search if moving away from marketplace
    if (viewId !== 'marketplace-view') {
        document.getElementById('global-search').value = '';
    } else {
        fetchListings();
    }
}

function updateNavBar() {
    const guestNav = document.getElementById('guest-nav');
    const userNav = document.getElementById('user-nav');
    const navUsername = document.getElementById('nav-username');
    
    if (State.token && State.user) {
        guestNav.classList.add('hidden');
        userNav.classList.remove('hidden');
        navUsername.textContent = State.user.username;
    } else {
        guestNav.classList.remove('hidden');
        userNav.classList.add('hidden');
    }
}

function logoutUser() {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    State.token = null;
    State.user = null;
    updateNavBar();
    showView('marketplace-view');
    showToast('Logged out successfully.');
}

// ----------------- PRODUCTS LOGIC -----------------
function getProductGradient(category) {
    return categoryGradients[category] || categoryGradients['Others'];
}

function getProductIcon(category) {
    return categoryIcons[category] || categoryIcons['Others'];
}

function renderProductGrid(products, gridId) {
    const grid = document.getElementById(gridId);
    grid.innerHTML = '';
    
    if (!products || products.length === 0) {
        grid.innerHTML = '<p class="empty-message">No listings match your criteria. Check back later!</p>';
        return;
    }
    
    products.forEach(p => {
        const card = document.createElement('div');
        const isSold = p.status === 'sold';
        const isClaimed = p.status === 'claimed';
        card.className = `product-card animate-fade-in ${isSold ? 'sold-item' : ''} ${isClaimed ? 'claimed-item' : ''}`;
        
        // Image setup
        let imageHtml = '';
        if (p.image_url) {
            imageHtml = `<img src="${p.image_url}" class="card-image" alt="${p.name}" onerror="this.onerror=null; this.parentNode.innerHTML='<div class=&quot;card-placeholder-gradient&quot; style=&quot;background: ${getProductGradient(p.category)}&quot;><i class=&quot;fa-solid ${getProductIcon(p.category)}&quot;></i></div>';">`;
        } else {
            imageHtml = `<div class="card-placeholder-gradient" style="background: ${getProductGradient(p.category)}"><i class="fa-solid ${getProductIcon(p.category)}"></i></div>`;
        }
        
        // Price label
        let priceLabel = `$${parseFloat(p.price).toFixed(2)}`;
        let badgeTypeClass = 'badge-sale';
        let typeText = 'For Sale';
        if (p.type === 'donation') {
            priceLabel = 'FREE';
            badgeTypeClass = 'badge-donation';
            typeText = 'Donation';
        }
        
        // Action Button or Sold tag
        let actionBtnHtml = `<button class="btn btn-primary card-action-btn view-details-btn" data-id="${p.id}"><i class="fa-solid fa-circle-info"></i> View</button>`;
        if (isSold) {
            actionBtnHtml = `<span class="badge badge-sold"><i class="fa-solid fa-ban"></i> Sold</span>`;
        } else if (isClaimed) {
            actionBtnHtml = `<span class="badge badge-claimed"><i class="fa-solid fa-check-double"></i> Claimed</span>`;
        }
        
        card.innerHTML = `
            <div class="card-image-wrapper">
                ${imageHtml}
                <div class="price-tag ${p.type === 'donation' ? 'donation-badge-tag' : ''}">${priceLabel}</div>
            </div>
            <div class="card-content">
                <div class="card-badges">
                    <span class="badge ${badgeTypeClass}">${typeText}</span>
                    <span class="badge badge-condition">${p.condition}</span>
                </div>
                <h3 class="card-title" title="${p.name}">${p.name}</h3>
                <p class="card-description">${p.description}</p>
                <div class="card-footer">
                    <span class="owner-name-tag"><i class="fa-solid fa-circle-user"></i> ${p.owner_name || 'Owner'}</span>
                    ${actionBtnHtml}
                </div>
            </div>
        `;
        
        // Attach click handlers to the view details button
        const viewBtn = card.querySelector('.view-details-btn');
        if (viewBtn) {
            viewBtn.addEventListener('click', () => openDetailsModal(p.id));
        }
        
        grid.appendChild(card);
    });
}

async function fetchListings(page = 1) {
    State.currentPage = page;

    const category = document.getElementById('filter-category').value;
    const type = document.getElementById('filter-type').value;
    const condition = document.getElementById('filter-condition').value;
    const searchVal = document.getElementById('global-search').value.trim();

    // Construct query parameters
    const params = new URLSearchParams();
    if (category) params.append('category', category);
    if (type) params.append('type', type);
    if (condition) params.append('condition', condition);
    if (searchVal) params.append('q', searchVal);
    params.append('page', page);
    params.append('limit', 12);
    params.append('sort_by', State.currentSort);
    params.append('order', State.currentOrder);

    const grid = document.getElementById('product-grid');
    grid.innerHTML = `
        <div class="grid-loader">
            <i class="fa-solid fa-circle-notch fa-spin loader-icon"></i>
            <p>Filtering listings...</p>
        </div>
    `;

    try {
        const url = `/api/products?${params.toString()}`;
        const data = await apiCall(url);
        const products = data.products;
        const pagination = data.pagination;
        State.listings = products;

        // Update items count
        document.getElementById('listings-count-text').textContent =
            `Showing ${(pagination.page - 1) * pagination.limit + 1}–${Math.min(pagination.page * pagination.limit, pagination.total)} of ${pagination.total} items`;

        renderProductGrid(products, 'product-grid');
        renderPagination(pagination);
    } catch (e) {
        showToast(e.message, 'error');
        grid.innerHTML = '<p class="empty-message">Failed to load marketplace listings.</p>';
    }
}

function renderPagination(pagination) {
    let container = document.getElementById('pagination-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'pagination-container';
        container.className = 'pagination-container';
        document.getElementById('product-grid').insertAdjacentElement('afterend', container);
    }

    if (pagination.total_pages <= 1) {
        container.innerHTML = '';
        return;
    }

    const { page, total_pages, has_prev, has_next } = pagination;

    // Build page number buttons (show at most 5 around current)
    let pageBtns = '';
    const range = 2;
    for (let i = Math.max(1, page - range); i <= Math.min(total_pages, page + range); i++) {
        pageBtns += `<button class="page-btn ${i === page ? 'page-btn-active' : ''}" onclick="fetchListings(${i})">${i}</button>`;
    }
    if (Math.max(1, page - range) > 1) pageBtns = `<button class="page-btn" onclick="fetchListings(1)">1</button><span class="page-ellipsis">…</span>` + pageBtns;
    if (Math.min(total_pages, page + range) < total_pages) pageBtns += `<span class="page-ellipsis">…</span><button class="page-btn" onclick="fetchListings(${total_pages})">${total_pages}</button>`;

    container.innerHTML = `
        <div class="pagination-bar">
            <button class="page-nav-btn" onclick="fetchListings(${page - 1})" ${!has_prev ? 'disabled' : ''}>
                <i class="fa-solid fa-chevron-left"></i> Prev
            </button>
            <div class="page-numbers">${pageBtns}</div>
            <button class="page-nav-btn" onclick="fetchListings(${page + 1})" ${!has_next ? 'disabled' : ''}>
                Next <i class="fa-solid fa-chevron-right"></i>
            </button>
        </div>
    `;
}

// ----------------- DETAILS MODAL -----------------
async function openDetailsModal(productId) {
    const modal = document.getElementById('details-modal');
    modal.classList.remove('hidden');
    
    // Show quick skeleton loading
    document.getElementById('details-title').textContent = "Loading Item...";
    document.getElementById('details-description').textContent = "Retrieving detailed circular metrics and product parameters...";
    document.getElementById('details-image-container').innerHTML = `<i class="fa-solid fa-circle-notch fa-spin loader-icon"></i>`;
    document.getElementById('details-recommendations').innerHTML = `<p class="empty-message">Recalculating similarity vector scores...</p>`;
    document.getElementById('details-action-container').innerHTML = '';
    
    try {
        const product = await apiCall(`/api/products/${productId}`);
        
        // Populate modal data
        document.getElementById('details-title').textContent = product.name;
        document.getElementById('details-description').textContent = product.description;
        
        // Owner Data
        document.getElementById('details-owner-name').textContent = product.owner_name;
        document.getElementById('details-owner-email').textContent = product.owner_email;
        
        // Badges
        const typeBadge = document.getElementById('details-type-badge');
        typeBadge.textContent = product.type === 'sale' ? 'For Sale' : 'Donation';
        typeBadge.className = `badge ${product.type === 'sale' ? 'badge-sale' : 'badge-donation'}`;
        
        const catBadge = document.getElementById('details-category-badge');
        catBadge.textContent = product.category;
        catBadge.className = 'badge badge-condition';
        
        const condBadge = document.getElementById('details-condition-badge');
        condBadge.textContent = `Condition: ${product.condition}`;
        condBadge.className = 'badge badge-condition';
        
        // Price Tag
        const priceTag = document.getElementById('details-price-badge');
        if (product.type === 'donation') {
            priceTag.textContent = 'FREE';
            priceTag.classList.add('donation-badge-tag');
        } else {
            priceTag.textContent = `$${parseFloat(product.price).toFixed(2)}`;
            priceTag.classList.remove('donation-badge-tag');
        }
        
        // Image Container
        const imgContainer = document.getElementById('details-image-container');
        if (product.image_url) {
            imgContainer.innerHTML = `<img src="${product.image_url}" alt="${product.name}" onerror="this.onerror=null; this.parentNode.innerHTML='<div class=&quot;card-placeholder-gradient&quot; style=&quot;background: ${getProductGradient(product.category)}; width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; font-size: 5rem;&quot;><i class=&quot;fa-solid ${getProductIcon(product.category)}&quot;></i></div>';">`;
        } else {
            imgContainer.innerHTML = `<div class="card-placeholder-gradient" style="background: ${getProductGradient(product.category)}; width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; font-size: 5rem;"><i class="fa-solid ${getProductIcon(product.category)}"></i></div>`;
        }
        
        // Action Button logic based on status and user identity
        const actionContainer = document.getElementById('details-action-container');
        actionContainer.innerHTML = '';
        
        const isOwner = State.user && State.user.id === product.user_id;
        
        if (product.status !== 'available') {
            const label = product.status === 'sold' ? 'Sold Out' : 'Claimed';
            actionContainer.innerHTML = `<button class="btn btn-outline btn-block" disabled><i class="fa-solid fa-lock"></i> ${label}</button>`;
        } else if (isOwner) {
            actionContainer.innerHTML = `<button class="btn btn-outline-success btn-block" disabled><i class="fa-solid fa-circle-check"></i> Your Listing</button>`;
        } else if (!State.token) {
            const loginPrompt = document.createElement('button');
            loginPrompt.className = 'btn btn-primary btn-block';
            loginPrompt.innerHTML = `<i class="fa-solid fa-right-to-bracket"></i> Login to Buy / Claim`;
            loginPrompt.addEventListener('click', () => {
                closeDetailsModal();
                showView('login-view');
            });
            actionContainer.appendChild(loginPrompt);
        } else {
            const actionBtn = document.createElement('button');
            actionBtn.className = 'btn btn-success btn-block';
            if (product.type === 'sale') {
                actionBtn.innerHTML = `<i class="fa-solid fa-cart-shopping"></i> Purchase for $${parseFloat(product.price).toFixed(2)}`;
            } else {
                actionBtn.innerHTML = `<i class="fa-solid fa-heart"></i> Claim Donation for Free`;
            }
            
            actionBtn.addEventListener('click', async () => {
                actionBtn.disabled = true;
                actionBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Processing...`;
                try {
                    const result = await apiCall(`/api/products/${product.id}/purchase`, 'POST');
                    showToast(result.message);
                    closeDetailsModal();
                    
                    // Refetch listings if we are on marketplace
                    if (State.activeView === 'marketplace-view') {
                        fetchListings();
                    } else if (State.activeView === 'profile-view') {
                        fetchUserProfile();
                    }
                } catch (txErr) {
                    showToast(txErr.message, 'error');
                    actionBtn.disabled = false;
                    actionBtn.innerHTML = product.type === 'sale' ? `<i class="fa-solid fa-cart-shopping"></i> Purchase` : `<i class="fa-solid fa-heart"></i> Claim Donation`;
                }
            });
            actionContainer.appendChild(actionBtn);
        }
        
        // Render Similar Recommendations
        renderRecommendations(product.recommendations);
        
    } catch (e) {
        showToast(e.message, 'error');
        closeDetailsModal();
    }
}

function closeDetailsModal() {
    document.getElementById('details-modal').classList.add('hidden');
}

function renderRecommendations(recs) {
    const grid = document.getElementById('details-recommendations');
    grid.innerHTML = '';
    
    if (!recs || recs.length === 0) {
        grid.innerHTML = '<p class="empty-message">No similar active listings found at the moment.</p>';
        return;
    }
    
    recs.forEach(r => {
        const item = document.createElement('div');
        item.className = 'rec-card animate-fade-in';
        
        let priceTag = `$${parseFloat(r.price).toFixed(2)}`;
        if (r.type === 'donation') {
            priceTag = 'FREE';
        }
        
        let imageStub = '';
        if (r.image_url) {
            imageStub = `<img src="${r.image_url}" alt="${r.name}" onerror="this.onerror=null; this.parentNode.innerHTML='<i class=&quot;fa-solid ${getProductIcon(r.category)}&quot; style=&quot;color: var(--color-text-muted); font-size: 1.8rem;&quot;></i>';">`;
        } else {
            imageStub = `<i class="fa-solid ${getProductIcon(r.category)}" style="color: var(--color-text-muted); font-size: 1.8rem;"></i>`;
        }
        
        // Similarity score formatting
        const simPercent = Math.round((r.similarity_score || 0) * 100);
        
        item.innerHTML = `
            <div class="rec-image-stub" style="background: ${getProductGradient(r.category)}">
                ${imageStub}
            </div>
            <p class="rec-title" title="${r.name}">${r.name}</p>
            <div class="rec-meta">
                <span class="rec-price">${priceTag}</span>
                <span class="rec-similarity">${simPercent}% match</span>
            </div>
        `;
        
        item.addEventListener('click', () => {
            // Re-open details modal with this product ID
            openDetailsModal(r.id);
        });
        
        grid.appendChild(item);
    });
}

// ----------------- PROFILE VIEW LOGIC -----------------
async function fetchUserProfile() {
    if (!State.token) return;
    
    try {
        const data = await apiCall('/api/users/profile');
        
        // Update user stats headers
        document.getElementById('profile-username').textContent = data.user.username;
        document.getElementById('profile-email').textContent = data.user.email;
        
        // Update Eco Metrics
        document.getElementById('metric-co2').textContent = `${data.impact.total_co2_saved} kg`;
        document.getElementById('metric-diverted').textContent = data.impact.items_diverted;
        document.getElementById('metric-score').textContent = `${data.impact.impact_points} pts`;
        
        // Render accomplishments badges showcase
        renderBadges(data.impact.badges);
        
        // Render grids
        renderProfileGrid(data.listings, 'my-listings-grid', 'listings');
        renderProfileGrid(data.purchases, 'my-purchases-grid', 'purchases');
        renderProfileGrid(data.donations, 'my-donations-grid', 'donations');
        
    } catch (e) {
        showToast(e.message, 'error');
    }
}

function renderBadges(badges) {
    const container = document.getElementById('badges-container');
    container.innerHTML = '';
    
    const badgeIcons = {
        'eco_pioneer': 'fa-seedling',
        'waste_warrior': 'fa-recycle',
        'green_donor': 'fa-hand-holding-heart',
        'circular_legend': 'fa-trophy'
    };
    
    Object.keys(badges).forEach(key => {
        const badge = badges[key];
        const item = document.createElement('div');
        item.className = `badge-item ${badge.earned ? '' : 'unearned'}`;
        
        item.innerHTML = `
            <span class="badge-status-tag">${badge.earned ? 'Earned' : 'Locked'}</span>
            <div class="badge-icon-wrapper">
                <i class="fa-solid ${badgeIcons[key] || 'fa-award'}"></i>
            </div>
            <p class="badge-title">${badge.title}</p>
            <p class="badge-desc" title="${badge.description}">${badge.description}</p>
        `;
        
        container.appendChild(item);
    });
}

function renderProfileGrid(items, gridId, mode) {
    const grid = document.getElementById(gridId);
    grid.innerHTML = '';
    
    if (!items || items.length === 0) {
        let emptyText = "No items found.";
        if (mode === 'listings') emptyText = "You haven't listed any items yet.";
        else if (mode === 'purchases') emptyText = "You haven't purchased or claimed any items yet.";
        else if (mode === 'donations') emptyText = "No donation claims tracked. Help the loop by listing item type as Donation!";
        
        grid.innerHTML = `<p class="empty-message">${emptyText}</p>`;
        return;
    }
    
    items.forEach(p => {
        const card = document.createElement('div');
        const isSold = p.status === 'sold';
        const isClaimed = p.status === 'claimed';
        card.className = `product-card animate-fade-in ${isSold ? 'sold-item' : ''} ${isClaimed ? 'claimed-item' : ''}`;
        
        // Image setup
        let imageHtml = '';
        if (p.image_url) {
            imageHtml = `<img src="${p.image_url}" class="card-image" alt="${p.name}" onerror="this.onerror=null; this.parentNode.innerHTML='<div class=&quot;card-placeholder-gradient&quot; style=&quot;background: ${getProductGradient(p.category)}&quot;><i class=&quot;fa-solid ${getProductIcon(p.category)}&quot;></i></div>';">`;
        } else {
            imageHtml = `<div class="card-placeholder-gradient" style="background: ${getProductGradient(p.category)}"><i class="fa-solid ${getProductIcon(p.category)}"></i></div>`;
        }
        
        // Price label
        let priceLabel = `$${parseFloat(p.price).toFixed(2)}`;
        let badgeTypeClass = 'badge-sale';
        let typeText = 'For Sale';
        if (p.type === 'donation') {
            priceLabel = 'FREE';
            badgeTypeClass = 'badge-donation';
            typeText = 'Donation';
        }
        
        // Status Badge / Transaction details
        let badgeStatusHtml = '';
        if (mode === 'listings') {
            if (isSold) {
                badgeStatusHtml = `<span class="badge badge-sold"><i class="fa-solid fa-ban"></i> Sold</span>`;
            } else if (isClaimed) {
                badgeStatusHtml = `<span class="badge badge-claimed"><i class="fa-solid fa-check-double"></i> Claimed</span>`;
            } else {
                badgeStatusHtml = `<span class="badge badge-sale"><i class="fa-solid fa-circle-check"></i> Active</span>`;
            }
        } else if (mode === 'purchases') {
            const label = p.transaction_type === 'donation' ? 'Claimed' : 'Bought';
            badgeStatusHtml = `<span class="badge badge-donation"><i class="fa-solid fa-circle-check"></i> ${label}</span>`;
        } else if (mode === 'donations') {
            badgeStatusHtml = `<span class="badge badge-donation"><i class="fa-solid fa-heart"></i> Claimed by ${p.claimer_name}</span>`;
        }
        
        card.innerHTML = `
            <div class="card-image-wrapper">
                ${imageHtml}
                <div class="price-tag ${p.type === 'donation' ? 'donation-badge-tag' : ''}">${priceLabel}</div>
            </div>
            <div class="card-content">
                <div class="card-badges">
                    <span class="badge ${badgeTypeClass}">${typeText}</span>
                    <span class="badge badge-condition">${p.condition}</span>
                    ${badgeStatusHtml}
                </div>
                <h3 class="card-title" title="${p.name}">${p.name}</h3>
                <p class="card-description">${p.description}</p>
                <div class="card-footer">
                    ${mode === 'purchases' ? `<span class="owner-name-tag"><i class="fa-solid fa-shop"></i> Owner: ${p.owner_name}</span>` : `<span class="owner-name-tag"><i class="fa-solid fa-calendar"></i> ${new Date(p.created_at || Date.now()).toLocaleDateString()}</span>`}
                    <button class="btn btn-outline card-action-btn view-details-btn" data-id="${p.id}"><i class="fa-solid fa-eye"></i> View</button>
                </div>
            </div>
        `;
        
        card.querySelector('.view-details-btn').addEventListener('click', () => openDetailsModal(p.id));
        
        grid.appendChild(card);
    });
}

// Tab Switching
function switchProfileTab(tabId, btnId) {
    const tabs = ['tab-listings', 'tab-purchases', 'tab-donations'];
    tabs.forEach(t => {
        const panel = document.getElementById(t);
        const btn = document.getElementById(`tab-${t.split('-')[1]}-btn`);
        if (t === tabId) {
            panel.classList.remove('hidden');
            btn.classList.add('active');
        } else {
            panel.classList.add('hidden');
            btn.classList.remove('active');
        }
    });
}

// ----------------- LISTING MODAL LOGIC -----------------
function openCreateModal() {
    if (!State.token) {
        showToast('Please log in to list products.', 'warning');
        showView('login-view');
        return;
    }
    document.getElementById('create-modal').classList.remove('hidden');
}

function closeCreateModal() {
    document.getElementById('create-modal').classList.add('hidden');
    document.getElementById('create-product-form').reset();
    document.getElementById('create-price').disabled = false;
    
    // Reset image preview state
    document.getElementById('upload-preview').src = '';
    document.getElementById('upload-preview-container').classList.add('hidden');
    document.getElementById('upload-zone').classList.remove('hidden');
    document.getElementById('create-image').value = '';
}

// ----------------- EVENT INITIALIZERS -----------------
document.addEventListener('DOMContentLoaded', () => {
    // 0. Parse OAuth Redirect token params
    const urlParams = new URLSearchParams(window.location.search);
    const oauthToken = urlParams.get('token');
    const oauthUserId = urlParams.get('id');
    const oauthUsername = urlParams.get('username');

    if (oauthToken && oauthUserId && oauthUsername) {
        State.token = oauthToken;
        State.user = {
            id: parseInt(oauthUserId),
            username: oauthUsername
        };
        localStorage.setItem('token', oauthToken);
        localStorage.setItem('user', JSON.stringify(State.user));
        
        // Clean URL search parameters
        const cleanUrl = window.location.protocol + "//" + window.location.host + window.location.pathname;
        window.history.replaceState({ path: cleanUrl }, '', cleanUrl);
        
        showToast(`Welcome back, ${oauthUsername}!`);
    }

    // 1. Initial State Sync
    updateNavBar();
    fetchListings();
    
    // 2. Navigation Actions
    document.getElementById('nav-logo').addEventListener('click', (e) => {
        e.preventDefault();
        showView('marketplace-view');
    });
    
    document.getElementById('nav-login-btn').addEventListener('click', () => showView('login-view'));
    document.getElementById('nav-register-btn').addEventListener('click', () => showView('register-view'));
    document.getElementById('nav-profile-btn').addEventListener('click', () => {
        showView('profile-view');
        fetchUserProfile();
    });
    document.getElementById('nav-logout-btn').addEventListener('click', logoutUser);
    document.getElementById('nav-create-btn').addEventListener('click', openCreateModal);
    
    // Switch auth views links
    document.getElementById('switch-to-register').addEventListener('click', (e) => {
        e.preventDefault();
        showView('register-view');
    });
    document.getElementById('switch-to-login').addEventListener('click', (e) => {
        e.preventDefault();
        showView('login-view');
    });
    
    // Modal Close Triggers
    document.getElementById('create-close-btn').addEventListener('click', closeCreateModal);
    document.getElementById('create-cancel-btn').addEventListener('click', closeCreateModal);
    document.getElementById('details-close-btn').addEventListener('click', closeDetailsModal);
    
    // Close on clicking outside overlays
    window.addEventListener('click', (e) => {
        const createModal = document.getElementById('create-modal');
        const detailsModal = document.getElementById('details-modal');
        if (e.target === createModal) closeCreateModal();
        if (e.target === detailsModal) closeDetailsModal();
    });
    
    // 3. Form Submissions
    
    // Auth: Register Form
    document.getElementById('register-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('register-username').value;
        const email = document.getElementById('register-email').value;
        const password = document.getElementById('register-password').value;
        const submitBtn = document.getElementById('register-submit-btn');
        
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Creating Account...`;
        
        try {
            const data = await apiCall('/api/auth/register', 'POST', { username, email, password });
            showToast(data.message);
            document.getElementById('register-form').reset();
            showView('login-view');
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `Register Account`;
        }
    });
    
    // Auth: Login Form
    document.getElementById('login-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const identity = document.getElementById('login-identity').value;
        const password = document.getElementById('login-password').value;
        const submitBtn = document.getElementById('login-submit-btn');
        
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Authenticating...`;
        
        try {
            const data = await apiCall('/api/auth/login', 'POST', { identity, password });
            State.token = data.token;
            State.user = data.user;
            
            localStorage.setItem('token', data.token);
            localStorage.setItem('user', JSON.stringify(data.user));
            
            showToast(`Welcome back, ${data.user.username}!`);
            document.getElementById('login-form').reset();
            updateNavBar();
            showView('marketplace-view');
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `Login to Account`;
        }
    });
    
    // Create Listing Form
    document.getElementById('create-product-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const name = document.getElementById('create-name').value;
        const category = document.getElementById('create-category').value;
        const description = document.getElementById('create-description').value;
        const condition = document.getElementById('create-condition').value;
        const type = document.getElementById('create-type').value;
        const price = document.getElementById('create-price').value;
        let image_url = document.getElementById('create-image').value;
        
        const fileInput = document.getElementById('create-image-file');
        
        const submitBtn = document.getElementById('create-submit-btn');
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Submitting...`;
        
        try {
            // 1. If local file is selected, upload it first
            if (fileInput.files && fileInput.files.length > 0) {
                submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Uploading Image...`;
                const formData = new FormData();
                formData.append('image', fileInput.files[0]);
                
                const uploadRes = await fetch('/api/upload', {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${State.token}`
                    },
                    body: formData
                });
                
                const uploadData = await uploadRes.json();
                if (!uploadRes.ok) {
                    throw new Error(uploadData.message || 'Image upload failed.');
                }
                
                image_url = uploadData.image_url;
            }
            
            // 2. Post the product
            submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Listing Item...`;
            const result = await apiCall('/api/products', 'POST', {
                name, category, description, condition, type, price, image_url
            });
            showToast(result.message);
            closeCreateModal();
            fetchListings();
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `<i class="fa-solid fa-cloud-arrow-up"></i> List Item`;
        }
    });
    
    // Listen to Listing Type to disable price if Donation
    document.getElementById('create-type').addEventListener('change', (e) => {
        const priceInput = document.getElementById('create-price');
        if (e.target.value === 'donation') {
            priceInput.value = '0.00';
            priceInput.disabled = true;
        } else {
            priceInput.disabled = false;
        }
    });
    
    // 4. Filtering and Real-time Search
    document.getElementById('filter-category').addEventListener('change', fetchListings);
    document.getElementById('filter-type').addEventListener('change', fetchListings);
    document.getElementById('filter-condition').addEventListener('change', fetchListings);
    
    document.getElementById('clear-filters-btn').addEventListener('click', () => {
        document.getElementById('filter-category').value = '';
        document.getElementById('filter-type').value = '';
        document.getElementById('filter-condition').value = '';
        document.getElementById('global-search').value = '';
        fetchListings();
    });
    
    // Real-time Search with Debounce
    document.getElementById('global-search').addEventListener('input', () => {
        clearTimeout(State.searchDebounceTimer);
        State.searchDebounceTimer = setTimeout(() => {
            // Run search if active view is profile, switch to marketplace first
            if (State.activeView !== 'marketplace-view') {
                showView('marketplace-view');
            } else {
                fetchListings();
            }
        }, 250);
    });
    
    // 5. Profile Tab switching
    document.getElementById('tab-listings-btn').addEventListener('click', () => {
        switchProfileTab('tab-listings');
    });
    document.getElementById('tab-purchases-btn').addEventListener('click', () => {
        switchProfileTab('tab-purchases');
    });
    document.getElementById('tab-donations-btn').addEventListener('click', () => {
        switchProfileTab('tab-donations');
    });

    // 6. Drag and Drop File Upload Event Listeners
    const uploadZone = document.getElementById('upload-zone');
    const imageFileInput = document.getElementById('create-image-file');
    const previewContainer = document.getElementById('upload-preview-container');
    const previewImage = document.getElementById('upload-preview');
    const removeUploadBtn = document.getElementById('remove-upload-btn');
    
    // Clicking on zone triggers file browser
    uploadZone.addEventListener('click', () => {
        imageFileInput.click();
    });
    
    // Handle dragover and dragleave highlights
    ['dragenter', 'dragover'].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            uploadZone.classList.add('dragover');
        }, false);
    });
    
    ['dragleave', 'drop'].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            uploadZone.classList.remove('dragover');
        }, false);
    });
    
    // Handle dropped files
    uploadZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files && files.length > 0) {
            imageFileInput.files = files;
            handleFileSelect(files[0]);
        }
    });
    
    // Handle input selection files
    imageFileInput.addEventListener('change', (e) => {
        if (e.target.files && e.target.files.length > 0) {
            handleFileSelect(e.target.files[0]);
        }
    });
    
    function handleFileSelect(file) {
        if (!file.type.startsWith('image/')) {
            showToast('Please upload an image file.', 'error');
            return;
        }
        
        // 4MB limit check
        if (file.size > 4 * 1024 * 1024) {
            showToast('File size exceeds 4MB limit.', 'error');
            return;
        }
        
        const reader = new FileReader();
        reader.onload = (e) => {
            previewImage.src = e.target.result;
            uploadZone.classList.add('hidden');
            previewContainer.classList.remove('hidden');
        };
        reader.readAsDataURL(file);
    }
    
    // Handle removing uploaded file preview
    removeUploadBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        imageFileInput.value = '';
        previewImage.src = '';
        previewContainer.classList.add('hidden');
        uploadZone.classList.remove('hidden');
        document.getElementById('create-image').value = '';
    });
});
