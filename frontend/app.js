const API = '';  // same origin

// ── State ────────────────────────────────────────────────────────────────────
let state = {
  mode: 'browse',   // 'browse' | 'search'
  page: 1,
  pageSize: 50,
  query: '',
  activeVideoId: null,
  highlightTerms: [],
};

// ── DOM refs ─────────────────────────────────────────────────────────────────
const searchInput   = document.getElementById('search-input');
const searchBtn     = document.getElementById('search-btn');
const clearBtn      = document.getElementById('clear-btn');
const totalCount    = document.getElementById('total-count');
const listHeader    = document.getElementById('list-header');
const videoList     = document.getElementById('video-list');
const prevBtn       = document.getElementById('prev-btn');
const nextBtn       = document.getElementById('next-btn');
const pageIndicator = document.getElementById('page-indicator');
const viewerPlaceholder = document.getElementById('viewer-placeholder');
const viewerContent = document.getElementById('viewer-content');
const viewerTitle   = document.getElementById('viewer-title');
const viewerMeta    = document.getElementById('viewer-meta');
const viewerYtLink  = document.getElementById('viewer-yt-link');
const transcriptLines = document.getElementById('transcript-lines');

// ── Utilities ────────────────────────────────────────────────────────────────
async function apiFetch(path) {
  const res = await fetch(API + path);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

function formatTimestamp(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  if (h > 0) return `${h}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`;
  return `${m}:${String(s).padStart(2,'0')}`;
}

function highlightText(text, terms) {
  if (!terms.length) return escapeHtml(text);
  const escaped = terms.map(t => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const re = new RegExp(`(${escaped.join('|')})`, 'gi');
  return escapeHtml(text).replace(re, '<mark>$1</mark>');
}

function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// ── List rendering ───────────────────────────────────────────────────────────
function renderList(items, isSearch) {
  videoList.innerHTML = '';
  items.forEach(item => {
    const li = document.createElement('li');
    if (item.video_id === state.activeVideoId) li.classList.add('active');

    const meta = item.metadata;

    const titleEl = document.createElement('div');
    titleEl.className = 'video-title';
    titleEl.textContent = meta?.title || item.video_id;
    li.appendChild(titleEl);

    if (meta?.duration || meta?.published_time) {
      const metaRow = document.createElement('div');
      metaRow.className = 'video-meta-row';
      if (meta.duration) {
        const dur = document.createElement('span');
        dur.className = 'video-duration';
        dur.textContent = meta.duration;
        metaRow.appendChild(dur);
      }
      if (meta.published_time) {
        const pub = document.createElement('span');
        pub.className = 'video-published';
        pub.textContent = meta.published_time;
        metaRow.appendChild(pub);
      }
      li.appendChild(metaRow);
    }

    if (isSearch && item.snippet) {
      const snipEl = document.createElement('div');
      snipEl.className = 'search-snippet';
      snipEl.innerHTML = item.snippet;
      li.appendChild(snipEl);
    }

    li.addEventListener('click', () => {
      state.activeVideoId = item.video_id;
      document.querySelectorAll('#video-list li').forEach(el => el.classList.remove('active'));
      li.classList.add('active');
      loadTranscript(item.video_id, isSearch ? item.matching_lines : null, item.metadata);
    });

    videoList.appendChild(li);
  });
}

function updatePagination(hasMore) {
  pageIndicator.textContent = `Page ${state.page}`;
  prevBtn.disabled = state.page <= 1;
  nextBtn.disabled = !hasMore;
}

// ── Browse mode ───────────────────────────────────────────────────────────────
async function loadBrowse() {
  state.mode = 'browse';
  listHeader.textContent = 'All videos';

  const [items, countData] = await Promise.all([
    apiFetch(`/api/transcripts?page=${state.page}&page_size=${state.pageSize}`),
    state.page === 1 ? apiFetch('/api/transcripts/count') : Promise.resolve(null),
  ]);

  if (countData) {
    totalCount.textContent = `${countData.total.toLocaleString()} transcripts`;
  }

  renderList(items, false);
  updatePagination(items.length === state.pageSize);
}

// ── Search mode ───────────────────────────────────────────────────────────────
async function loadSearch(query) {
  state.mode = 'search';
  state.query = query;

  const looksLikeId = /^[A-Za-z0-9_\-]+$/.test(query.trim()) && query.length > 6;
  const param = looksLikeId
    ? `video_id=${encodeURIComponent(query.trim())}`
    : `q=${encodeURIComponent(query.trim())}`;

  listHeader.textContent = looksLikeId ? `ID: ${query}` : `"${query}"`;
  totalCount.textContent = '';

  const items = await apiFetch(`/api/search?${param}&page=${state.page}&page_size=20`);

  state.highlightTerms = looksLikeId ? [] : query.trim().split(/\s+/).filter(Boolean);

  if (items.length === 0) {
    videoList.innerHTML = '<li style="padding:14px;color:var(--muted)">No results found.</li>';
    updatePagination(false);
    return;
  }

  renderList(items, true);
  updatePagination(items.length === 20);
}

// ── Transcript viewer ─────────────────────────────────────────────────────────
async function loadTranscript(videoId, preloadedLines, preloadedMeta) {
  viewerPlaceholder.classList.add('collapsed');
  viewerContent.hidden = false;
  viewerYtLink.href = `https://www.youtube.com/watch?v=${videoId}`;

  transcriptLines.innerHTML = '<div style="color:var(--muted);padding:8px">Loading…</div>';

  const data = await apiFetch(`/api/transcripts/${videoId}`);
  const meta = data.metadata || preloadedMeta;

  viewerTitle.textContent = meta?.title || videoId;
  viewerMeta.innerHTML = '';
  if (meta) {
    if (meta.duration) {
      const s = document.createElement('span'); s.textContent = meta.duration;
      viewerMeta.appendChild(s);
    }
    if (meta.view_count) {
      const s = document.createElement('span'); s.textContent = meta.view_count;
      viewerMeta.appendChild(s);
    }
    if (meta.published_time) {
      const s = document.createElement('span'); s.textContent = meta.published_time;
      viewerMeta.appendChild(s);
    }
    const idSpan = document.createElement('span');
    idSpan.className = 'viewer-video-id';
    idSpan.textContent = videoId;
    viewerMeta.appendChild(idSpan);
  }

  const matchTs = new Set((preloadedLines || []).map(l => l.timestamp));

  transcriptLines.innerHTML = '';
  data.lines.forEach(line => {
    const row = document.createElement('div');
    row.className = 't-line' + (matchTs.has(line.timestamp) ? ' highlight' : '');
    row.dataset.ts = line.timestamp;

    const tsEl = document.createElement('span');
    tsEl.className = 't-ts';
    tsEl.textContent = formatTimestamp(line.timestamp);
    tsEl.title = `Open at this point on YouTube`;
    tsEl.addEventListener('click', () => {
      window.open(
        `https://www.youtube.com/watch?v=${videoId}&t=${Math.floor(line.timestamp)}`,
        '_blank', 'noopener'
      );
    });

    const textEl = document.createElement('span');
    textEl.className = 't-text';
    textEl.innerHTML = highlightText(line.text, state.highlightTerms);

    row.appendChild(tsEl);
    row.appendChild(textEl);
    transcriptLines.appendChild(row);
  });

  const firstHighlight = transcriptLines.querySelector('.highlight');
  if (firstHighlight) {
    firstHighlight.scrollIntoView({ behavior: 'smooth', block: 'center' });
  } else {
    document.getElementById('viewer').scrollTop = 0;
  }
}

// ── Events ────────────────────────────────────────────────────────────────────
searchBtn.addEventListener('click', () => {
  const q = searchInput.value.trim();
  if (!q) return;
  state.page = 1;
  loadSearch(q);
});

searchInput.addEventListener('keydown', e => {
  if (e.key === 'Enter') searchBtn.click();
});

clearBtn.addEventListener('click', () => {
  searchInput.value = '';
  state.page = 1;
  state.highlightTerms = [];
  loadBrowse();
});

prevBtn.addEventListener('click', () => {
  if (state.page <= 1) return;
  state.page--;
  state.mode === 'search' ? loadSearch(state.query) : loadBrowse();
});

nextBtn.addEventListener('click', () => {
  state.page++;
  state.mode === 'search' ? loadSearch(state.query) : loadBrowse();
});

// ── Init ──────────────────────────────────────────────────────────────────────
loadBrowse();
