// Roomcards Web UI - Modernized Implementation with Infinite Scroll, Quality Filter, Live Search and Dark-Slate UI

(async function() {
    console.log('[INFO] Roomcards Web UI initialisieren...');

    // Lese URL-Query-Parameter für initiale Filter
    const urlParams = new URLSearchParams(window.location.search);
    const urlInitialFeedUrl = urlParams.get('feed_url') || null;
    const hasUrlKeywords = urlParams.has('keywords');
    const hasUrlTags = urlParams.has('tags');
    const hasUrlTagMode = urlParams.has('tag_mode');
    const urlInitialKeywords = urlParams.get('keywords') || '';
    const urlInitialTags = urlParams.get('tags') || '';
    const urlInitialTagMode = urlParams.get('tag_mode') || 'any';

    let config = {};
    let allRooms = [];
    let favorites = [];
    let predefinedTags = [];
    let globalTagCatalog = new Map(); // Globaler, persistenter Tag-Katalog { tag: count }
    let activeChipTags = new Set();
    let currentFilters = {
        keywords: '',
        tags: [],
        tagMode: 'any',
        quality: 'all',
        region: '',
        tab: 'all',
        refreshIntervalSeconds: 15,
        fetchLimit: 90
    };
    let currentPage = 1;
    let hasMore = true;
    let isLoadingMore = false;
    let isInitialLoading = false;
    let refreshTimer = null;
    let activityWatchTimer = null;
    let roomsRequestController = null;
    let roomsRequestGeneration = 0;
    let tabSelectionGeneration = 0;
    let liveSearchDebounceTimer = null;
    let similarSourceRoom = null;
    let hasLoadedRoomsOnce = false;
    let selectedAutocompleteIndex = -1;
    let activeHoverPreview = null;

    let currentSortBy = 'viewers';
    let currentSortDir = 'desc';

    // DOM-Elemente
    const keywordsInput = document.getElementById('keywords');
    const searchSpinner = document.getElementById('search-spinner');
    const tagsInput = document.getElementById('tags');
    const activeTagLabel = document.getElementById('active-tag-label');
    const tagAutocomplete = document.getElementById('tag-autocomplete');
    const tagModeSelect = document.getElementById('tag-mode');
    const regionSelect = document.getElementById('region-select');
    const sortSelect = document.getElementById('sort-select');
    const sortDirBtn = document.getElementById('sort-dir-btn');
    const refreshIntervalSelect = document.getElementById('refresh-interval');
    const fetchLimitSelect = document.getElementById('fetch-limit');
    const applyButton = document.getElementById('apply-filters');
    const grid = document.getElementById('roomcards-grid');
    const mainContainer = document.getElementById('main-scroll-container') || document.querySelector('main');
    const scrollSentinel = document.getElementById('scroll-sentinel');
    const infiniteLoading = document.getElementById('infinite-loading');
    const statusDiv = document.getElementById('status');
    const loadingMsg = document.getElementById('loading-msg');
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tagChipsContainer = document.getElementById('tag-chips');
    const activeFilterBar = document.getElementById('active-filter-bar');
    const activeTagBadges = document.getElementById('active-tag-badges');
    const btnClearAllTags = document.getElementById('btn-clear-all-tags');
    const similarBackBtn = document.getElementById('similar-back-btn');
    const tagSelect = document.getElementById('tag-select'); // legacy fallback
    const advancedFilters = document.querySelector('.advanced-filters');

    function cleanTagJs(raw) {
        let s = String(raw || '').trim();
        if (!s) return '';
        if (s.includes('&')) {
            const txt = document.createElement('textarea');
            txt.innerHTML = s;
            s = txt.value;
        }
        const match = s.match(/\/(?:tags?|hashtags)\/([^/"' >?#]+)/i) || 
                      s.match(/[?&](?:tags?|hashtags)=([^&"' >#]+)/i) ||
                      s.match(/^(?:tags?|hashtags):([^/"' >?#]+)/i);
        let text = '';
        if (match) {
            try {
                text = decodeURIComponent(match[1]);
            } catch (e) {
                text = match[1];
            }
        } else {
            text = s.replace(/<[^>]+>/g, '').trim();
            if (text.startsWith('http://') || text.startsWith('https://') || text.startsWith('www.') || text.includes('/') || text.includes('href=')) {
                const parts = text.split(/[\/\s]+/).filter(p => p.length > 0 && !p.startsWith('href='));
                text = parts.length > 0 ? parts[parts.length - 1] : text;
            }
        }
        return text.trim().toLowerCase().replace(/^#+/, '').replace(/\/+$/, '').trim();
    }

    function mergeTags(chipTags, freeTextTags) {
        const seen = new Set();
        const merged = [];
        [...chipTags, ...freeTextTags].forEach(tag => {
            const cleaned = cleanTagJs(tag);
            if (cleaned && !seen.has(cleaned)) {
                seen.add(cleaned);
                merged.push(cleaned);
            }
        });
        return merged;
    }

    function freeTextTags() {
        return (tagsInput && tagsInput.value ? tagsInput.value : '')
            .split(/[\s,]+/)
            .map(t => cleanTagJs(t))
            .filter(t => t.length > 0);
    }

    function showStatus(message, type = 'info') {
        if (!statusDiv) return;
        statusDiv.textContent = message;
        statusDiv.className = `status status-${type}`;
        console.log(`[${type.toUpperCase()}] ${message}`);
    }

    // Aktualisiert den globalen Tag-Katalog (wächst permanent und wird nie gelöscht)
    function enrichGlobalTagCatalog(rooms) {
        if (Array.isArray(rooms)) {
            rooms.forEach(room => {
                const tags = [].concat(room.tags || [], room.tags_list || []);
                tags.forEach(t => {
                    const clean = cleanTagJs(t);
                    if (clean) {
                        const current = globalTagCatalog.get(clean) || 0;
                        globalTagCatalog.set(clean, current + 1);
                    }
                });
            });
        }
    }

    function getSortedGlobalTags() {
        const curatedList = (predefinedTags || [])
            .map(cleanTagJs)
            .filter(Boolean);
        const curatedIndexMap = new Map();
        curatedList.forEach((t, i) => curatedIndexMap.set(t, i));

        return Array.from(globalTagCatalog.entries())
            .sort((a, b) => {
                const aCount = a[1] || 0;
                const bCount = b[1] || 0;
                if (aCount > 0 && bCount === 0) return -1;
                if (bCount > 0 && aCount === 0) return 1;
                if (aCount !== bCount) return bCount - aCount;

                const aCurated = curatedIndexMap.has(a[0]);
                const bCurated = curatedIndexMap.has(b[0]);
                if (aCurated && bCurated) {
                    return curatedIndexMap.get(a[0]) - curatedIndexMap.get(b[0]);
                }
                if (aCurated) return -1;
                if (bCurated) return 1;
                return a[0].localeCompare(b[0]);
            })
            .map(([tag, count]) => ({ tag, count }));
    }

    function renderTagChips() {
        if (!tagChipsContainer) return;
        tagChipsContainer.innerHTML = '';
        const allGlobal = getSortedGlobalTags();
        
        const visibleTags = Array.from(activeChipTags);
        // Schlanke Quickbar: maximal 7 Top-Tags anzeigen
        const pool = allGlobal.slice(0, 7).map(s => s.tag);
        pool.forEach(tag => {
            if (!activeChipTags.has(tag)) {
                visibleTags.push(tag);
            }
        });

        visibleTags.forEach(tag => {
            const chip = document.createElement('button');
            chip.type = 'button';
            chip.className = 'tag-chip' + (activeChipTags.has(tag) ? ' active' : '');
            chip.textContent = `#${tag}`;
            chip.addEventListener('click', () => toggleTagChip(tag));
            tagChipsContainer.appendChild(chip);
        });

        renderActiveFilterBar();
        renderTagSelectLegacy();
    }

    function renderActiveFilterBar() {
        if (!activeFilterBar || !activeTagBadges) return;
        activeTagBadges.innerHTML = '';
        if (activeChipTags.size === 0) {
            activeFilterBar.style.display = 'none';
            return;
        }
        activeFilterBar.style.display = 'flex';
        activeChipTags.forEach(tag => {
            const badge = document.createElement('span');
            badge.className = 'active-tag-badge tag-badge';
            badge.innerHTML = `<span>#${tag}</span><button class="btn-remove-badge btn-close" type="button" title="Tag #${tag} entfernen">×</button>`;
            badge.querySelector('.btn-remove-badge').addEventListener('click', (e) => {
                e.stopPropagation();
                toggleTagChip(tag);
            });
            activeTagBadges.appendChild(badge);
        });
    }

    if (btnClearAllTags) {
        btnClearAllTags.addEventListener('click', () => {
            activeChipTags.clear();
            renderTagChips();
            applyFilters();
        });
    }

    function renderTagSelectLegacy() {
        if (!tagSelect) return;
        tagSelect.innerHTML = '<option value="">Tag wählen...</option>';
        const allGlobal = getSortedGlobalTags();
        allGlobal.forEach(({ tag }) => {
            const opt = document.createElement('option');
            opt.value = tag;
            opt.textContent = `#${tag}`;
            tagSelect.appendChild(opt);
        });
    }

    function toggleTagChip(tag) {
        const rawTags = String(tag || '').split(/[\s,]+/).filter(Boolean);
        if (rawTags.length === 0) return;
        rawTags.forEach(raw => {
            const cleaned = cleanTagJs(raw);
            if (!cleaned) return;
            if (activeChipTags.has(cleaned)) {
                activeChipTags.delete(cleaned);
            } else {
                activeChipTags.add(cleaned);
            }
        });
        renderTagChips();
        applyFilters();
    }

    function showTagAutocomplete(query) {
        if (!tagAutocomplete) return;
        const words = String(query || '').split(/[\s,]+/).filter(Boolean);
        const lastWord = words.length > 0 ? words[words.length - 1] : '';
        const q = cleanTagJs(lastWord);
        const allGlobal = getSortedGlobalTags();
        let matches = [];

        if (!q) {
            matches = allGlobal.slice(0, 100);
        } else {
            matches = allGlobal.filter(item => item.tag.includes(q)).slice(0, 100);
        }

        // Tags im Dropdown strikt alphabetisch sortieren
        matches.sort((a, b) => a.tag.localeCompare(b.tag));

        if (matches.length === 0) {
            tagAutocomplete.innerHTML = '';
            tagAutocomplete.style.display = 'none';
            selectedAutocompleteIndex = -1;
            return;
        }

        tagAutocomplete.innerHTML = '';
        selectedAutocompleteIndex = -1;

        matches.forEach((itemObj) => {
            const tag = itemObj.tag;
            const isSelected = activeChipTags.has(tag);
            const item = document.createElement('div');
            item.className = 'tag-autocomplete-item' + (isSelected ? ' active' : '');
            item.innerHTML = `<span class="tag-item-name">#${tag}</span>${isSelected ? '<span class="tag-item-check">✓</span>' : ''}`;
            item.addEventListener('click', () => {
                toggleTagChip(tag);
                if (tagsInput) tagsInput.value = '';
                showTagAutocomplete('');
            });
            tagAutocomplete.appendChild(item);
        });

        tagAutocomplete.style.display = 'block';
    }

    if (tagsInput) {
        tagsInput.addEventListener('input', (e) => {
            showTagAutocomplete(e.target.value);
        });
        tagsInput.addEventListener('focus', (e) => {
            showTagAutocomplete(e.target.value);
        });
        tagsInput.addEventListener('click', (e) => {
            showTagAutocomplete(e.target.value);
        });
        tagsInput.addEventListener('keydown', (e) => {
            const hasAutocomplete = tagAutocomplete && tagAutocomplete.style.display !== 'none';
            const items = hasAutocomplete ? tagAutocomplete.querySelectorAll('.tag-autocomplete-item') : [];

            if (e.key === ' ' || e.key === 'Spacebar') {
                const words = tagsInput.value.split(/[\s,]+/).filter(Boolean);
                if (words.length > 0) {
                    e.preventDefault();
                    words.forEach(w => {
                        const cleaned = cleanTagJs(w);
                        if (cleaned) activeChipTags.add(cleaned);
                    });
                    tagsInput.value = '';
                    renderTagChips();
                    applyFilters();
                    if (tagAutocomplete) tagAutocomplete.style.display = 'none';
                    return;
                }
            }

            if (e.key === 'Enter') {
                e.preventDefault();
                if (hasAutocomplete && selectedAutocompleteIndex >= 0 && selectedAutocompleteIndex < items.length) {
                    items[selectedAutocompleteIndex].click();
                } else if (tagsInput.value.trim()) {
                    toggleTagChip(tagsInput.value.trim());
                    tagsInput.value = '';
                    if (tagAutocomplete) tagAutocomplete.style.display = 'none';
                }
                return;
            }

            if (!hasAutocomplete || items.length === 0) return;

            if (e.key === 'ArrowDown') {
                e.preventDefault();
                selectedAutocompleteIndex = (selectedAutocompleteIndex + 1) % items.length;
                updateAutocompleteSelection(items);
            } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                selectedAutocompleteIndex = (selectedAutocompleteIndex - 1 + items.length) % items.length;
                updateAutocompleteSelection(items);
            } else if (e.key === 'Escape') {
                tagAutocomplete.style.display = 'none';
            }
        });
    }

    function updateAutocompleteSelection(items) {
        items.forEach((item, idx) => {
            item.classList.toggle('selected', idx === selectedAutocompleteIndex);
            if (idx === selectedAutocompleteIndex) {
                item.scrollIntoView({ block: 'nearest' });
            }
        });
    }

    document.addEventListener('click', (e) => {
        if (tagAutocomplete && !e.target.closest('.tag-input-container')) {
            tagAutocomplete.style.display = 'none';
        }
    });



    if (regionSelect) {
        regionSelect.addEventListener('change', () => {
            applyFilters();
        });
    }

    if (sortSelect) {
        sortSelect.addEventListener('change', () => {
            currentSortBy = sortSelect.value;
            renderRoomcards(allRooms);
        });
    }

    if (sortDirBtn) {
        sortDirBtn.addEventListener('click', () => {
            currentSortDir = currentSortDir === 'desc' ? 'asc' : 'desc';
            sortDirBtn.textContent = currentSortDir === 'desc' ? '↓' : '↑';
            sortDirBtn.title = currentSortDir === 'desc' ? 'Sortierung: Absteigend (Klick für Aufsteigend)' : 'Sortierung: Aufsteigend (Klick für Absteigend)';
            renderRoomcards(allRooms);
        });
    }

    function syncChipsFromTags(tags) {
        activeChipTags = new Set(
            (tags || [])
                .map(t => cleanTagJs(t))
                .filter(t => t.length > 0)
        );
        renderTagChips();
    }

    function updateActiveTagLabel() {
        if (!activeTagLabel) return;
        activeTagLabel.textContent = currentFilters.tagMode === 'exclude'
            ? '🚫 Ausgeschlossene Tags:'
            : '🏷️ Aktive Tags:';
    }

    async function loadConfig() {
        try {
            const resp = await fetch('/api/config');
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
            config = await resp.json();
            predefinedTags = [].concat(config.all_tags || [], config.predefined_tags || []);
            predefinedTags.forEach(t => {
                const clean = cleanTagJs(t);
                if (clean && !globalTagCatalog.has(clean)) {
                    globalTagCatalog.set(clean, 0);
                }
            });
            return true;
        } catch (e) {
            console.error('[ERROR] Config laden fehlgeschlagen:', e);
            showStatus('Konfiguration konnte nicht geladen werden', 'error');
            return false;
        }
    }

    async function loadSettings() {
        try {
            const resp = await fetch('/api/settings');
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
            const settings = await resp.json();
            currentFilters.keywords = hasUrlKeywords ? urlInitialKeywords : (settings.roomcard_web_keywords || '');
            currentFilters.tags = hasUrlTags ? urlInitialTags.split(',').map(t => t.trim()).filter(t => t.length > 0) : (settings.roomcard_web_tags || []);
            currentFilters.tagMode = hasUrlTagMode ? urlInitialTagMode : (settings.roomcard_web_tag_mode || 'any');
            currentFilters.refreshIntervalSeconds = settings.roomcard_refresh_interval_seconds ?? 15;
            if (settings.roomcard_fetch_limit !== undefined && settings.roomcard_fetch_limit !== null) {
                currentFilters.fetchLimit = parseInt(settings.roomcard_fetch_limit, 10);
            }
            if (keywordsInput) keywordsInput.value = currentFilters.keywords;
            const lowerTags = currentFilters.tags.map(t => String(t).trim().toLowerCase());
            syncChipsFromTags(lowerTags);
            if (tagModeSelect) tagModeSelect.value = currentFilters.tagMode;
            updateActiveTagLabel();
            if (refreshIntervalSelect) refreshIntervalSelect.value = String(currentFilters.refreshIntervalSeconds);
            if (fetchLimitSelect) fetchLimitSelect.value = String(currentFilters.fetchLimit);
        } catch (e) {
            console.error('[ERROR] Einstellungen laden fehlgeschlagen:', e);
        }
    }

    let saveSettingsDebounceTimer = null;
    function saveSettingsDebounced() {
        clearTimeout(saveSettingsDebounceTimer);
        saveSettingsDebounceTimer = setTimeout(saveSettings, 300);
    }

    async function saveSettings() {
        try {
            await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    roomcard_web_keywords: currentFilters.keywords,
                    roomcard_web_tags: currentFilters.tags,
                    roomcard_web_tag_mode: currentFilters.tagMode,
                    roomcard_refresh_interval_seconds: currentFilters.refreshIntervalSeconds,
                    roomcard_fetch_limit: currentFilters.fetchLimit
                })
            });
        } catch (e) {
            console.error('[ERROR] Einstellungen speichern fehlgeschlagen:', e);
        }
    }

    async function loadFavorites() {
        try {
            const resp = await fetch('/api/favorites');
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
            const data = await resp.json();
            favorites = data.favorites || [];
        } catch (e) {
            console.error('[ERROR] Favoriten laden fehlgeschlagen:', e);
        }
    }

    async function toggleFavorite(room, favBtn) {
        const username = room.username || room.room_name || '';
        if (!username) return;
        const isFavorite = favorites.includes(username.toLowerCase());
        const thumbnailUrl = room.img || room.image || room.thumbnail || '';
        try {
            const resp = await fetch('/api/favorites', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    username,
                    favorite: !isFavorite,
                    thumbnail_url: thumbnailUrl && !thumbnailUrl.includes('placeholder.svg') ? thumbnailUrl : undefined
                })
            });
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
            const data = await resp.json();
            favorites = data.favorites || [];
            const nowFavorite = favorites.includes(username.toLowerCase());
            if (favBtn) {
                favBtn.className = `btn-favorite${nowFavorite ? ' active' : ''}`;
                favBtn.textContent = nowFavorite ? '★' : '☆';
            }
        } catch (e) {
            console.error('[ERROR] Favorit umschalten fehlgeschlagen:', e);
            showStatus(`Fehler: ${e.message}`, 'error');
        }
    }

    function updateRoomsLoadedStatus(count, maxQuota, hasMoreRooms) {
        if (maxQuota > 0) {
            if (count >= maxQuota) {
                showStatus(`${count} Rooms geladen (Limit erreicht)`);
            } else if (!hasMoreRooms) {
                showStatus(`${count} Rooms geladen (keine weiteren verfügbar)`);
            } else {
                showStatus(`${count} von ${maxQuota} Rooms geladen (weitere durch Scrollen)`);
            }
        } else {
            if (hasMoreRooms) {
                showStatus(`${count} Rooms geladen (weitere durch Scrollen)`);
            } else {
                showStatus(`${count} Rooms geladen (keine weiteren verfügbar)`);
            }
        }
    }

    async function loadRoomcards(resetPage = true) {
        const requestGeneration = ++roomsRequestGeneration;
        if (resetPage && roomsRequestController) {
            roomsRequestController.abort();
        }
        const requestController = new AbortController();
        if (resetPage) {
            roomsRequestController = requestController;
        }
        if (resetPage) {
            currentPage = 1;
            hasMore = true;
            isInitialLoading = true;
            if (searchSpinner) searchSpinner.style.display = 'inline-block';
            showStatus('Roomcards werden geladen...');
        }

        try {
            const maxQuota = (currentFilters.fetchLimit !== undefined && currentFilters.fetchLimit !== null)
                ? parseInt(currentFilters.fetchLimit, 10)
                : 90;
            const initialLimit = (maxQuota > 0) ? maxQuota : 90;

            const params = new URLSearchParams({
                keywords: currentFilters.keywords || '',
                tags: currentFilters.tags.join(','),
                tag_match_mode: currentFilters.tagMode || 'any',
                quality: currentFilters.quality || 'all',
                region: currentFilters.region || '',
                tab: currentFilters.tab || 'all',
                page: '1',
                limit: String(initialLimit)
            });
            if (currentFilters.tab === 'activity') {
                params.set('keywords', '');
                params.set('tags', '');
            }
            if (urlInitialFeedUrl) {
                params.append('feed_url', urlInitialFeedUrl);
            }

            const resp = await fetch(`/api/rooms?${params}`, {
                signal: requestController.signal
            });
            if (!resp.ok) {
                const err = await resp.json();
                throw new Error(err.error || `HTTP ${resp.status}`);
            }

            const data = await resp.json();
            if (requestGeneration !== roomsRequestGeneration || currentFilters.tab !== params.get('tab')) {
                return false;
            }
            const fetchedRooms = data.rooms || [];
            allRooms = fetchedRooms;
            hasLoadedRoomsOnce = true;
            currentPage = Math.max(1, Math.ceil(initialLimit / 90));
            hasMore = (data.has_more !== false) && (maxQuota === 0 || allRooms.length < maxQuota);

            enrichGlobalTagCatalog(allRooms);
            renderTagChips();

            if (fetchedRooms.length === 0) {
                showStatus('Keine Rooms mit den aktuellen Filtern gefunden.', 'info');
                grid.innerHTML = '<p class="empty-state">Keine Rooms mit den aktuellen Filtern gefunden.</p>';
                return false;
            }

            if (similarSourceRoom) {
                showSimilarRooms(similarSourceRoom);
                return true;
            }

            updateRoomsLoadedStatus(allRooms.length, maxQuota, hasMore);
            renderRoomcards(allRooms);

            if (resetPage && mainContainer) {
                mainContainer.scrollTop = 0;
            }
            return true;
        } catch (e) {
            if (e.name === 'AbortError' || requestGeneration !== roomsRequestGeneration) {
                return false;
            }
            console.error('[ERROR] Roomcards laden fehlgeschlagen:', e);
            if (hasLoadedRoomsOnce) {
                showStatus(`Roomcards konnten nicht geladen werden: ${e.message} — letzter Stand wird angezeigt.`, 'error');
                return false;
            }
            showStatus(`Fehler beim Laden der Rooms: ${e.message}`, 'error');
            grid.innerHTML = '<p class="error-state">Fehler beim Laden der Rooms.</p>';
            return false;
        } finally {
            if (requestGeneration === roomsRequestGeneration) {
                if (searchSpinner) searchSpinner.style.display = 'none';
                if (loadingMsg) loadingMsg.style.display = 'none';
                isInitialLoading = false;
                if (roomsRequestController === requestController) {
                    roomsRequestController = null;
                }
            }
        }
    }

    async function loadNextPage() {
        if (isLoadingMore || isInitialLoading || !hasMore || similarSourceRoom) return;
        const requestGeneration = roomsRequestGeneration;
        const maxQuota = (currentFilters.fetchLimit !== undefined && currentFilters.fetchLimit !== null)
            ? parseInt(currentFilters.fetchLimit, 10)
            : 90;
        if (maxQuota > 0 && allRooms.length >= maxQuota) {
            hasMore = false;
            return;
        }
        isLoadingMore = true;
        if (infiniteLoading) infiniteLoading.style.display = 'flex';

        const nextPage = currentPage + 1;
        const remaining = maxQuota > 0 ? (maxQuota - allRooms.length) : 90;
        const batchLimit = Math.min(90, remaining);

        try {
            const params = new URLSearchParams({
                keywords: currentFilters.keywords || '',
                tags: currentFilters.tags.join(','),
                tag_match_mode: currentFilters.tagMode || 'any',
                quality: currentFilters.quality || 'all',
                region: currentFilters.region || '',
                tab: currentFilters.tab || 'all',
                page: String(nextPage),
                limit: String(batchLimit)
            });
            if (currentFilters.tab === 'activity') {
                params.set('keywords', '');
                params.set('tags', '');
            }
            if (urlInitialFeedUrl) {
                params.append('feed_url', urlInitialFeedUrl);
            }

            const resp = await fetch(`/api/rooms?${params}`, {
                signal: roomsRequestController?.signal
            });
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
            const data = await resp.json();
            if (requestGeneration !== roomsRequestGeneration) return;
            const newRooms = data.rooms || [];

            if (newRooms.length > 0) {
                currentPage = nextPage;
                const existingKeys = new Set(allRooms.map(roomKey));
                const distinctNewRooms = newRooms.filter(r => !existingKeys.has(roomKey(r)));

                allRooms.push(...distinctNewRooms);
                enrichGlobalTagCatalog(distinctNewRooms);
                renderTagChips();

                const fragment = document.createDocumentFragment();
                distinctNewRooms.forEach(room => {
                    const card = createRoomcard(room);
                    fragment.appendChild(card);
                });
                grid.appendChild(fragment);

                hasMore = (data.has_more !== false) && (distinctNewRooms.length > 0) && (maxQuota === 0 || allRooms.length < maxQuota);
                updateRoomsLoadedStatus(allRooms.length, maxQuota, hasMore);
            } else {
                hasMore = false;
                updateRoomsLoadedStatus(allRooms.length, maxQuota, false);
            }
        } catch (e) {
            console.warn('[WARN] Fehler beim Nachladen der nächsten Seite:', e);
        } finally {
            isLoadingMore = false;
            if (infiniteLoading) infiniteLoading.style.display = 'none';
        }
    }

    function setupInfiniteScroll() {
        if (scrollSentinel) {
            const observer = new IntersectionObserver((entries) => {
                const entry = entries[0];
                if (entry && entry.isIntersecting) {
                    if (!isLoadingMore && !isInitialLoading && hasMore && !similarSourceRoom) {
                        loadNextPage();
                    }
                }
            }, {
                root: mainContainer || null,
                rootMargin: '400px',
                threshold: 0.05
            });
            observer.observe(scrollSentinel);
        }

        // Zusätzlicher robuster Fallback für Scroll-Events im Hauptcontainer
        if (mainContainer) {
            mainContainer.addEventListener('scroll', () => {
                if (isLoadingMore || isInitialLoading || !hasMore || similarSourceRoom) return;
                const scrollRemaining = mainContainer.scrollHeight - (mainContainer.scrollTop + mainContainer.clientHeight);
                if (scrollRemaining < 450) {
                    loadNextPage();
                }
            }, { passive: true });
        }
    }

    function roomKey(room) {
        return String(room.username || room.room_name || '').trim().toLowerCase();
    }

    function roomTagSet(room) {
        return new Set(
            (room.tags || [])
                .map(cleanTagJs)
                .filter(t => t.length > 0)
        );
    }

    function roomSubjectKeywords(room) {
        const raw = String(room.subject || room.room_subject || '');
        const noTags = raw.replace(/<[^>]+>/g, '');
        const text = document.createElement('div');
        text.innerHTML = noTags;
        const decoded = (text.textContent || '').replace(/\s+/g, ' ').trim();
        const matches = decoded.toLowerCase().match(/[a-z0-9]{4,}/g) || [];
        return new Set(matches);
    }

    function intersectionSize(setA, setB) {
        let count = 0;
        setA.forEach(v => { if (setB.has(v)) count += 1; });
        return count;
    }

    function roomSimilarityScore(room, candidate) {
        if (roomKey(room) === roomKey(candidate)) return -1;
        let score = intersectionSize(roomTagSet(room), roomTagSet(candidate)) * 100;
        score += intersectionSize(roomSubjectKeywords(room), roomSubjectKeywords(candidate)) * 10;
        if (String(room.current_show || '').trim().toLowerCase() === String(candidate.current_show || '').trim().toLowerCase()) {
            score += 2;
        }
        const rc = String(room.country || '').trim().toLowerCase();
        const cc = String(candidate.country || '').trim().toLowerCase();
        if (rc && rc === cc) {
            score += 1;
        }
        return score;
    }

    function getSimilarRooms(room, candidates, limit = 30) {
        const scored = [];
        const fallback = [];
        candidates.forEach(candidate => {
            const ck = roomKey(candidate);
            if (!ck || ck === roomKey(room)) return;
            const score = roomSimilarityScore(room, candidate);
            if (score > 0) {
                scored.push([score, ck, candidate]);
            } else {
                const viewers = parseInt(candidate.num_users, 10) || 0;
                fallback.push([viewers, ck, candidate]);
            }
        });
        scored.sort((a, b) => (b[0] - a[0]) || a[1].localeCompare(b[1]));
        const results = scored.slice(0, limit).map(item => item[2]);
        if (results.length < limit) {
            const used = new Set(results.map(roomKey));
            fallback.sort((a, b) => (b[0] - a[0]) || a[1].localeCompare(b[1]));
            for (const [, ck, candidate] of fallback) {
                if (!used.has(ck)) {
                    results.push(candidate);
                    used.add(ck);
                    if (results.length >= limit) break;
                }
            }
        }
        return results;
    }

    function showSimilarRooms(room) {
        similarSourceRoom = room;
        if (similarBackBtn) similarBackBtn.style.display = 'block';
        const related = getSimilarRooms(room, allRooms);
        const username = String(room.username || room.room_name || 'Room').trim() || 'Room';
        if (related.length > 0) {
            showStatus(`Ähnliche Rooms zu ${username}: ${related.length}`, 'info');
            renderRoomcards(related, true);
        } else {
            showStatus(`Keine ähnlichen Rooms zu ${username} gefunden.`, 'info');
            grid.innerHTML = '<p class="empty-state">Keine ähnlichen Rooms gefunden.</p>';
        }
    }

    function clearSimilarRoomsView() {
        similarSourceRoom = null;
        if (similarBackBtn) similarBackBtn.style.display = 'none';
        loadRoomcards(true);
    }

    if (similarBackBtn) similarBackBtn.addEventListener('click', clearSimilarRoomsView);

    function positionAdvancedFilters() {
        if (!advancedFilters?.open) return;
        const summary = advancedFilters.querySelector('summary');
        const popup = advancedFilters.querySelector('.extra-filter-group');
        if (!summary || !popup) return;
        const summaryRect = summary.getBoundingClientRect();
        const popupWidth = Math.min(280, window.innerWidth - 24);
        const left = Math.max(12, Math.min(
            summaryRect.left,
            window.innerWidth - popupWidth - 12
        ));
        popup.style.left = `${left}px`;
        popup.style.top = `${summaryRect.bottom + 6}px`;
        popup.style.width = `${popupWidth}px`;
    }

    if (advancedFilters) {
        advancedFilters.addEventListener('toggle', () => {
            if (advancedFilters.open) {
                requestAnimationFrame(positionAdvancedFilters);
            }
        });
        window.addEventListener('resize', positionAdvancedFilters);
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && advancedFilters.open) {
                advancedFilters.open = false;
                e.stopPropagation();
            }
        });
        document.addEventListener('click', (e) => {
            if (advancedFilters.open && !advancedFilters.contains(e.target)) {
                advancedFilters.open = false;
            }
        });
    }

    function getRoomUptimeSeconds(room) {
        if (!room) return 0;
        if (room.seconds_online !== undefined && room.seconds_online !== null && Number(room.seconds_online) > 0) {
            return Number(room.seconds_online);
        }
        const startTs = Number(room.start_timestamp || 0);
        if (startTs > 0) {
            const nowSec = Math.floor(Date.now() / 1000);
            return Math.max(0, nowSec - startTs);
        }
        return 0;
    }

    function isRoomHd(room) {
        if (!room) return false;
        if (room.is_hd) return true;
        const tags = (room.tags || []).map(t => String(t).toLowerCase());
        const subject = String(room.subject || room.room_subject || '').toLowerCase();
        const hdIndicators = ['1080p', '1080', '1080p+', '4k', '2k', '1440p', '1440', '60fps', 'uhd', '720p', '720', 'hd'];
        return hdIndicators.some(ind => tags.includes(ind) || subject.includes(ind));
    }

    function formatUptime(seconds) {
        const s = Number(seconds || 0);
        if (s <= 0) return '';
        if (s < 60) return `${s}s`;
        const m = Math.floor(s / 60);
        if (m < 60) return `${m}m`;
        const h = Math.floor(m / 60);
        const remM = m % 60;
        return remM > 0 ? `${h}h ${remM}m` : `${h}h`;
    }

    function getHypeRatio(room) {
        if (!room) return 0;
        const viewers = parseInt(room.num_users, 10) || 0;
        const followers = parseInt(room.num_followers, 10) || 0;
        if (followers <= 0 || viewers <= 0) return 0;
        return viewers / followers;
    }

    function formatHype(ratio) {
        if (!ratio || ratio <= 0) return '';
        const pct = ratio * 100;
        if (pct >= 10) {
            return `🔥 Hype ${pct.toFixed(0)}%`;
        } else if (pct >= 1) {
            return `🔥 Hype ${pct.toFixed(1)}%`;
        } else {
            return `🔥 Hype ${pct.toFixed(2)}%`;
        }
    }

    function sortRooms(rooms, sortBy = 'viewers', sortDir = 'desc') {
        if (!rooms || rooms.length <= 1) return rooms ? [...rooms] : [];
        const list = [...rooms];
        list.sort((a, b) => {
            let res = 0;
            if (sortBy === 'viewers') {
                res = (parseInt(b.num_users, 10) || 0) - (parseInt(a.num_users, 10) || 0);
            } else if (sortBy === 'uptime') {
                // Bei 'Gerade gestartet' (desc) sollen die jüngsten Streams (kürzeste Uptime) zuerst kommen
                res = getRoomUptimeSeconds(a) - getRoomUptimeSeconds(b);
            } else if (sortBy === 'name') {
                res = String(a.username || a.room_name || '').localeCompare(String(b.username || b.room_name || ''));
            } else if (sortBy === 'age') {
                const ageA = parseInt(a.display_age ?? a.age, 10) || 0;
                const ageB = parseInt(b.display_age ?? b.age, 10) || 0;
                res = ageA - ageB;
            } else if (sortBy === 'trend') {
                // Verhältnis Zuschauer zu Followers
                const ratioA = getHypeRatio(a);
                const ratioB = getHypeRatio(b);
                res = ratioB - ratioA;
                if (Math.abs(res) < 0.00001) {
                    res = (parseInt(b.num_users, 10) || 0) - (parseInt(a.num_users, 10) || 0);
                }
            }
            return sortDir === 'desc' ? res : -res;
        });
        return list;
    }

    function renderRoomcards(rooms, skipSort = false) {
        grid.innerHTML = '';
        if (loadingMsg) loadingMsg.style.display = 'none';

        const sortedRooms = skipSort ? rooms : sortRooms(rooms, currentSortBy, currentSortDir);
        const fragment = document.createDocumentFragment();

        sortedRooms.forEach(room => {
            const card = createRoomcard(room);
            fragment.appendChild(card);
        });

        grid.appendChild(fragment);
    }

    function createRoomcard(room) {
        const div = document.createElement('div');
        div.className = 'roomcard';

        const username = room.username || room.room_name || 'Unbekannt';
        const isActivePlayer = room._active_player === true;
        if (isActivePlayer) {
            div.classList.add('roomcard-active-player');
            div.setAttribute('data-active-player', 'true');
        }
        const subject = room.subject || room.room_subject || '';
        const thumbnail = resolveThumbnailUrl(room.img || room.image || room.thumbnail);
        const tags = room.tags || [];
        const isFavorite = favorites.includes(username.toLowerCase());

        const showLabel = String(room.current_show || '').trim().toLowerCase();
        const isLive = showLabel !== '' && showLabel !== 'offline' && showLabel !== 'interrupted';
        const viewers = Number(room.num_users || 0);
        const place = room.location || room.country || '';

        const imageContainer = document.createElement('div');
        imageContainer.className = 'roomcard-image-container';

        const uptimeSec = getRoomUptimeSeconds(room);
        const formattedUptime = formatUptime(uptimeSec);

        if (isLive) {
            const liveBadge = document.createElement('span');
            liveBadge.className = 'roomcard-live-badge';
            liveBadge.textContent = 'LIVE';
            imageContainer.appendChild(liveBadge);

            if (formattedUptime) {
                const uptimeBadge = document.createElement('span');
                uptimeBadge.className = 'roomcard-uptime-badge badge-uptime';
                uptimeBadge.textContent = `⏱ ${formattedUptime}`;
                uptimeBadge.setAttribute('title', `Stream läuft seit ${formattedUptime}`);
                imageContainer.appendChild(uptimeBadge);
            }
        } else {
            const offlineBadge = document.createElement('span');
            offlineBadge.className = 'roomcard-offline-badge';
            offlineBadge.textContent = 'OFFLINE';
            imageContainer.appendChild(offlineBadge);
            div.classList.add('roomcard-offline');
        }

        if (isActivePlayer) {
            const activeBadge = document.createElement('span');
            activeBadge.className = 'roomcard-active-player-badge';
            activeBadge.textContent = 'IM PLAYER';
            activeBadge.setAttribute('title', 'Dieser Room läuft bereits im PlayerGrid');
            imageContainer.appendChild(activeBadge);
        }

        const favBtn = document.createElement('button');
        favBtn.className = `btn-favorite${isFavorite ? ' active' : ''}`;
        favBtn.setAttribute('title', 'Favorit');
        favBtn.textContent = isFavorite ? '★' : '☆';
        imageContainer.appendChild(favBtn);

        const img = document.createElement('img');
        img.className = 'roomcard-thumbnail';
        img.loading = 'lazy';
        img.setAttribute('src', thumbnail);
        img.setAttribute('alt', username);
        img.addEventListener('error', () => {
            img.src = '/static/placeholder.svg';
        }, { once: true });
        imageContainer.appendChild(img);

        const progressBar = document.createElement('div');
        progressBar.className = 'roomcard-preview-progress';
        imageContainer.appendChild(progressBar);

        const preview = document.createElement('video');
        preview.className = 'roomcard-preview';
        preview.autoplay = true;
        preview.loop = true;
        preview.muted = true;
        preview.playsInline = true;
        preview.style.display = 'none';
        imageContainer.appendChild(preview);
        const previewSrc = `/preview-video/${encodeURIComponent(username.toLowerCase())}?height=480`;

        if (viewers > 0) {
            const viewersSpan = document.createElement('span');
            viewersSpan.className = 'roomcard-viewers';
            viewersSpan.textContent = viewers.toLocaleString('de-DE');
            imageContainer.appendChild(viewersSpan);
        }

        imageContainer.addEventListener('click', (e) => {
            if (e.target.closest('.btn-favorite')) return;
            handleLiveStart(room, div);
        });

        div.appendChild(imageContainer);

        const infoContainer = document.createElement('div');
        infoContainer.className = 'roomcard-info';

        const nameDiv = document.createElement('div');
        nameDiv.className = 'roomcard-name';
        nameDiv.setAttribute('title', username);
        const strongEl = document.createElement('strong');
        strongEl.textContent = username;
        nameDiv.appendChild(strongEl);
        infoContainer.appendChild(nameDiv);

        const hasHd = isRoomHd(room);
        const displayAge = parseInt(room.display_age ?? room.age, 10);
        const hypeRatio = getHypeRatio(room);

        if (place || hasHd || (displayAge > 0 && displayAge < 100) || hypeRatio > 0) {
            const metaDiv = document.createElement('div');
            metaDiv.className = 'roomcard-meta';
            const metaParts = [];
            if (hypeRatio > 0) metaParts.push(formatHype(hypeRatio));
            if (hasHd) metaParts.push('HD');
            if (displayAge > 0 && displayAge < 100) metaParts.push(`${displayAge} J.`);
            if (place) metaParts.push(place);
            if (metaParts.length > 0) {
                metaDiv.textContent = metaParts.join(' · ');
                infoContainer.appendChild(metaDiv);
            }
        }

        if (subject) {
            const subjectDiv = document.createElement('div');
            subjectDiv.className = 'roomcard-subject';
            subjectDiv.setAttribute('title', subject);
            subjectDiv.textContent = subject;
            infoContainer.appendChild(subjectDiv);
        }

        const cleanTags = (tags || []).map(cleanTagJs).filter(t => t.length > 0);
        if (cleanTags.length > 0) {
            const tagsDiv = document.createElement('div');
            tagsDiv.className = 'roomcard-tags';
            cleanTags.slice(0, 3).forEach(t => {
                const tagSpan = document.createElement('span');
                tagSpan.className = 'tag';
                tagSpan.textContent = `#${t}`;
                tagsDiv.appendChild(tagSpan);
            });
            infoContainer.appendChild(tagsDiv);
        }

        div.appendChild(infoContainer);

        const actionsDiv = document.createElement('div');
        actionsDiv.className = 'roomcard-actions card-footer';

        const playBtn = document.createElement('button');
        playBtn.className = 'btn btn-play btn-action-rec';
        playBtn.setAttribute('title', 'Stream aufnehmen & im Grid öffnen');
        playBtn.setAttribute('aria-label', 'Aufnahme');
        playBtn.textContent = '📥 Aufnahme';

        const previewTabBtn = document.createElement('button');
        previewTabBtn.className = 'btn btn-preview-tab';
        previewTabBtn.setAttribute('title', 'Vorschau in neuem Tab öffnen (HD)');
        previewTabBtn.setAttribute('aria-label', 'Vorschau in neuem Tab');
        previewTabBtn.textContent = '↗ Tab';

        const similarBtn = document.createElement('button');
        similarBtn.className = 'btn btn-similar';
        similarBtn.setAttribute('title', 'Ähnliche Rooms');
        similarBtn.textContent = 'Ähnliche';

        actionsDiv.appendChild(playBtn);
        actionsDiv.appendChild(previewTabBtn);
        actionsDiv.appendChild(similarBtn);

        div.appendChild(actionsDiv);

        playBtn.addEventListener('click', () => handleLiveStart(room, div));
        favBtn.addEventListener('click', () => toggleFavorite(room, favBtn));
        similarBtn.addEventListener('click', () => showSimilarRooms(room));
        previewTabBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            window.open(`/preview-tab/${encodeURIComponent(username.toLowerCase())}`, '_blank');
        });

        let hoverTimeout = null;
        let previewRequestGeneration = 0;
        let previewHovered = false;

        function resetPreviewState() {
            previewRequestGeneration += 1;
            if (hoverTimeout) {
                clearTimeout(hoverTimeout);
                hoverTimeout = null;
            }
            if (typeof preview.pause === 'function') {
                preview.pause();
            }
            preview.style.display = 'none';
            preview.removeAttribute('src');
            preview.src = '';
            if (typeof preview.load === 'function') {
                preview.load();
            }
            if (activeHoverPreview === preview) {
                activeHoverPreview = null;
            }
        }

        imageContainer.addEventListener('mouseenter', () => {
            previewHovered = true;
            if (activeHoverPreview && activeHoverPreview !== preview) {
                activeHoverPreview._roomcardPreviewCleanup?.();
            }
            resetPreviewState();
            const generation = previewRequestGeneration;
            hoverTimeout = setTimeout(() => {
                if (!previewHovered || generation !== previewRequestGeneration) return;
                preview.setAttribute('src', previewSrc);
                preview.style.display = 'block';
                activeHoverPreview = preview;
                if (typeof preview.play === 'function') {
                    preview.play().catch(() => {});
                }
            }, 500);
        });

        imageContainer.addEventListener('mouseleave', () => {
            previewHovered = false;
            resetPreviewState();
        });
        preview._roomcardPreviewCleanup = resetPreviewState;

        return div;
    }

    function resolveThumbnailUrl(source) {
        const value = String(source || '').trim();
        if (!value) return '/static/placeholder.svg';
        if (value.startsWith('data:image/')) return value;
        try {
            return new URL(value, 'https://roomimg.stream.highwebmedia.com').href;
        } catch (e) {
            console.warn('[WARN] Ungültige Thumbnail-URL:', value, e);
            return '/static/placeholder.svg';
        }
    }

    function flashAlreadyActive(cardEl) {
        if (!cardEl) return;
        const overlay = document.createElement('div');
        overlay.className = 'roomcard-already-active-overlay';
        overlay.textContent = 'Läuft bereits';
        cardEl.appendChild(overlay);
        setTimeout(() => overlay.remove(), 1500);
    }

    function flashResolutionNotSupported(cardEl, maxH) {
        if (!cardEl) return;
        const overlay = document.createElement('div');
        overlay.className = 'roomcard-already-active-overlay roomcard-resolution-error-overlay';
        overlay.textContent = maxH ? `Nur in ${maxH}p verfügbar` : 'Kein 1080p/2K verfügbar';
        cardEl.appendChild(overlay);
        setTimeout(() => overlay.remove(), 3500);
    }

    async function handleLiveStart(room, cardEl) {
        try {
            const roomUrl = room.room_url || `https://chaturbate.com/${room.username || room.room_name}/`;
            const source = room.playback_source || roomUrl;

            const payload = {
                action: 'open',
                room: {
                    username: room.username || room.room_name,
                    room_url: roomUrl,
                    playback_source: source
                }
            };

            const resp = await fetch('/api/open-room', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!resp.ok) {
                const err = await resp.json();
                throw new Error(err.error || 'Handoff fehlgeschlagen');
            }

            const data = await resp.json();
            if (data.status === 'already_active') {
                flashAlreadyActive(cardEl);
                return;
            }

            if (data.status === 'resolution_not_supported') {
                flashResolutionNotSupported(cardEl, data.max_height);
                const resLabel = data.max_height ? `${data.max_height}p` : 'unter 1080p';
                showStatus(`Stream für ${room.username || room.room_name} nicht gestartet: Nur in ${resLabel} verfügbar (Es werden nur 1080p und 2K unterstützt).`, 'error');
                return;
            }

            showStatus(`Live-Start für ${room.username || room.room_name} eingeleitet`, 'success');
        } catch (e) {
            console.error('[ERROR] Live-Start fehlgeschlagen:', e);
            showStatus(`Fehler: ${e.message}`, 'error');
        }
    }

    function scheduleAutoRefresh() {
        if (refreshTimer) {
            clearInterval(refreshTimer);
            refreshTimer = null;
        }
        if (currentFilters.refreshIntervalSeconds > 0) {
            refreshTimer = setInterval(async () => {
                const refreshed = await loadRoomcards(true);
                if (refreshed) refreshThumbnailsOnly();
            }, currentFilters.refreshIntervalSeconds * 1000);
        }
    }

    function stopActivityWatch() {
        if (activityWatchTimer) {
            clearInterval(activityWatchTimer);
            activityWatchTimer = null;
        }
    }

    function startActivityWatch() {
        stopActivityWatch();
        if (currentFilters.tab !== 'activity') return;
        let lastKeys = allRooms.map(roomKey).sort().join(',');
        let isCheckingActivity = false;
        const checkActivityState = async () => {
            if (currentFilters.tab !== 'activity' || isCheckingActivity) return;
            isCheckingActivity = true;
            try {
                const resp = await fetch('/api/activity-state', { cache: 'no-store' });
                if (!resp.ok) return;
                const data = await resp.json();
                if (currentFilters.tab !== 'activity' || !Array.isArray(data.active_player_keys)) return;
                const nextKeys = data.active_player_keys
                    .map(key => String(key).trim().toLowerCase())
                    .filter(Boolean)
                    .sort()
                    .join(',');
                if (nextKeys !== lastKeys) {
                    loadRoomcards(true);
                }
                lastKeys = nextKeys;
            } catch (e) {
                console.warn('[WARN] Aktivitätsstatus konnte nicht aktualisiert werden:', e);
            } finally {
                isCheckingActivity = false;
            }
        };
        checkActivityState();
        activityWatchTimer = setInterval(checkActivityState, 1500);
    }

    function applyFilters() {
        currentFilters.keywords = (keywordsInput && keywordsInput.value ? keywordsInput.value : '').trim();
        currentFilters.tags = mergeTags([...activeChipTags], freeTextTags());
        currentFilters.tagMode = tagModeSelect ? tagModeSelect.value : 'any';
        updateActiveTagLabel();
        currentFilters.region = regionSelect ? regionSelect.value : '';

        saveSettingsDebounced();
        loadRoomcards(true);
    }

    function setActiveTab(tab) {
        currentFilters.tab = tab;
        const selectionGeneration = ++tabSelectionGeneration;
        tabButtons.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.tab === tab);
        });
        stopActivityWatch();
        loadRoomcards(true).then(() => {
            if (
                tab === 'activity' &&
                currentFilters.tab === tab &&
                selectionGeneration === tabSelectionGeneration
            ) {
                startActivityWatch();
            }
        });
    }

    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => setActiveTab(btn.dataset.tab));
    });

    if (applyButton) applyButton.addEventListener('click', applyFilters);

        const refreshImagesBtn = document.getElementById('refresh-images-btn');
    if (refreshImagesBtn) {
        refreshImagesBtn.addEventListener('click', () => {
            refreshThumbnailsOnly();
        });
    }

    function refreshThumbnailsOnly() {
        const thumbnails = document.querySelectorAll('.roomcard-thumbnail');
        const timestamp = Date.now();
        thumbnails.forEach(img => {
            const currentSrc = img.getAttribute('src');
            if (!currentSrc || currentSrc.includes('placeholder.svg')) return;
            try {
                const url = new URL(img.src);
                if (url.protocol === 'data:') return;
                url.searchParams.set('t', timestamp);
                img.src = url.href;
            } catch (e) {
                console.warn('[WARN] Thumbnail konnte nicht aktualisiert werden:', currentSrc, e);
            }
        });
    }


    if (keywordsInput) {
        keywordsInput.addEventListener('input', () => {
            if (searchSpinner) searchSpinner.style.display = 'inline-block';
            clearTimeout(liveSearchDebounceTimer);
            liveSearchDebounceTimer = setTimeout(() => {
                applyFilters();
            }, 300);
        });
        keywordsInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                clearTimeout(liveSearchDebounceTimer);
                applyFilters();
            }
        });
    }

    if (tagModeSelect) {
        tagModeSelect.addEventListener('change', () => {
            currentFilters.tagMode = tagModeSelect.value;
            applyFilters();
        });
    }

    if (refreshIntervalSelect) {
        refreshIntervalSelect.addEventListener('change', () => {
            currentFilters.refreshIntervalSeconds = parseInt(refreshIntervalSelect.value, 10) || 0;
            saveSettingsDebounced();
            scheduleAutoRefresh();
        });
    }

    if (fetchLimitSelect) {
        fetchLimitSelect.addEventListener('change', () => {
            const parsedVal = parseInt(fetchLimitSelect.value, 10);
            currentFilters.fetchLimit = isNaN(parsedVal) ? 90 : parsedVal;
            saveSettingsDebounced();
            loadRoomcards(true);
        });
    }

    // Globale Tastatur-Shortcuts
    document.addEventListener('keydown', (e) => {
        const isInputActive = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName);

        if (e.key === 'Escape') {
            if (isInputActive) {
                document.activeElement.blur();
                return;
            }
            if (keywordsInput && (keywordsInput.value || activeChipTags.size > 0 || (tagsInput && tagsInput.value))) {
                keywordsInput.value = '';
                if (tagsInput) tagsInput.value = '';
                activeChipTags.clear();
                applyFilters();
            }
            return;
        }

        if (isInputActive) return;

        if (e.key === '/' || e.key === 's' || e.key === 'S') {
            if (keywordsInput) {
                e.preventDefault();
                keywordsInput.focus();
                keywordsInput.select();
            }
        } else if (e.key === 'r' || e.key === 'R') {
            e.preventDefault();
            loadRoomcards(true);
        } else if (e.key === '1') {
            setActiveTab('all');
        } else if (e.key === '2') {
            setActiveTab('activity');
        } else if (e.key === '3') {
            setActiveTab('favorites_live');
        } else if (e.key === '4') {
            setActiveTab('favorites_offline');
        }
    });

    // Startet die Anwendung
    const configLoaded = await loadConfig();
    if (configLoaded) {
        renderTagChips();
        await loadSettings();
        await loadFavorites();
        setActiveTab('all');
        scheduleAutoRefresh();
        setupInfiniteScroll();
    }

    console.log('[INFO] Roomcards Web UI bereit');
})();
