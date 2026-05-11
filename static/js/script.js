/* ============================================================
   ZENITH — front-end interactions
   ============================================================ */
(() => {
  // ---------- Helpers ----------
  const $ = (sel, root=document) => root.querySelector(sel);
  const $$ = (sel, root=document) => [...root.querySelectorAll(sel)];

  const api = async (url, opts={}) => {
    const res = await fetch(url, {
      headers: { 'Content-Type': 'application/json' },
      ...opts,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    if (!res.ok) throw new Error((await res.json().catch(()=>({}))).error || res.statusText);
    return res.status === 204 ? null : res.json();
  };

  const toast = (msg, type='info') => {
    const stack = $('#toastStack'); if (!stack) return;
    const t = document.createElement('div');
    t.className = `toast-item ${type}`;
    t.innerHTML = `<i class="bi ${type==='success'?'bi-check-circle-fill':type==='danger'?'bi-x-circle-fill':'bi-info-circle-fill'}"></i><span>${msg}</span>`;
    stack.appendChild(t);
    setTimeout(() => { t.style.opacity = 0; t.style.transform = 'translateX(120%)'; t.style.transition = 'all .3s'; }, 2600);
    setTimeout(() => t.remove(), 3000);
  };

  // ---------- Theme ----------
  const root = document.documentElement;
  const savedTheme = localStorage.getItem('theme') || 'dark';
  root.setAttribute('data-bs-theme', savedTheme);
  const toggleTheme = () => {
    const cur = root.getAttribute('data-bs-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-bs-theme', cur);
    localStorage.setItem('theme', cur);
    toast(`${cur === 'dark' ? '🌙 Dark' : '☀️ Light'} mode`, 'info');
  };
  $('#themeToggle')?.addEventListener('click', toggleTheme);
  $('#themeToggle2')?.addEventListener('click', toggleTheme);

  // Accent color
  const ACCENTS = { indigo:['#6366f1','#ec4899'], pink:['#ec4899','#f59e0b'], emerald:['#10b981','#22d3ee'], amber:['#f59e0b','#ef4444'], sky:['#0ea5e9','#6366f1'] };
  const applyAccent = (name) => {
    const c = ACCENTS[name]; if (!c) return;
    root.style.setProperty('--accent', c[0]);
    root.style.setProperty('--accent-2', c[1]);
    localStorage.setItem('accent', name);
  };
  applyAccent(localStorage.getItem('accent') || 'indigo');
  $$('.swatch').forEach(s => s.addEventListener('click', () => { applyAccent(s.dataset.accent); toast('Accent updated ✨','success'); }));

  // ---------- Clock ----------
  const clockEl = $('#clock');
  if (clockEl) {
    const tick = () => clockEl.textContent = new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'});
    tick(); setInterval(tick, 1000);
  }

  // ---------- Sidebar (mobile) ----------
  $('#sidebarToggle')?.addEventListener('click', () => $('.sidebar').classList.toggle('open'));

  // ---------- Task modal logic ----------
  const modalEl = $('#taskModal');
  const taskModal = modalEl ? new bootstrap.Modal(modalEl) : null;

  const resetForm = () => {
    ['id','title','description','category','due_date','due_time'].forEach(k => { const el = $(`#f-${k}`); if (el) el.value = k==='category' ? 'General' : ''; });
    $('#f-priority').value = 'medium';
    $('#f-recurring').value = 'none';
    $('#f-important').checked = false;
    $('#taskModalTitle').textContent = 'New Task';
  };

  const fillForm = (t) => {
    $('#f-id').value = t.id;
    $('#f-title').value = t.title;
    $('#f-description').value = t.description || '';
    $('#f-priority').value = t.priority;
    $('#f-category').value = t.category;
    $('#f-due_date').value = t.due_date || '';
    $('#f-due_time').value = t.due_time || '';
    $('#f-recurring').value = t.recurring || 'none';
    $('#f-important').checked = !!t.important;
    $('#taskModalTitle').textContent = 'Edit Task';
  };

  modalEl?.addEventListener('hidden.bs.modal', resetForm);

  $('#taskSaveBtn')?.addEventListener('click', async () => {
    const id = $('#f-id').value;
    const payload = {
      title: $('#f-title').value.trim(),
      description: $('#f-description').value,
      priority: $('#f-priority').value,
      category: $('#f-category').value,
      due_date: $('#f-due_date').value || null,
      due_time: $('#f-due_time').value || null,
      recurring: $('#f-recurring').value,
      important: $('#f-important').checked,
    };
    if (!payload.title) { toast('Title is required', 'danger'); return; }
    try {
      if (id) {
        await api(`/api/tasks/${id}`, { method:'PUT', body: payload });
        toast('Task updated', 'success');
      } else {
        await api('/api/tasks', { method:'POST', body: payload });
        toast('Task added ✨', 'success');
      }
      taskModal.hide();
      setTimeout(() => location.reload(), 350);
    } catch (e) { toast(e.message, 'danger'); }
  });

  // ---------- Task item interactions ----------
  document.body.addEventListener('click', async (e) => {
    const item = e.target.closest('.task-item');
    if (!item) return;

    if (e.target.closest('.delete-btn')) {
      const id = item.dataset.id;
      item.classList.add('removing');
      setTimeout(async () => {
        try { await api(`/api/tasks/${id}`, { method:'DELETE' }); toast('Task deleted', 'info'); item.remove(); checkAllDone(); }
        catch (err) { toast(err.message, 'danger'); item.classList.remove('removing'); }
      }, 250);
      return;
    }

    if (e.target.closest('.edit-btn')) {
      const id = item.dataset.id;
      try {
        const all = await api('/api/tasks');
        const t = all.find(x => x.id == id);
        if (t) { fillForm(t); taskModal.show(); }
      } catch (err) { toast(err.message, 'danger'); }
    }
  });

  document.body.addEventListener('change', async (e) => {
    if (!e.target.classList.contains('task-check')) return;
    const item = e.target.closest('.task-item');
    const id = item.dataset.id;
    const completed = e.target.checked;
    item.classList.add('completing');
    item.querySelector('.task-title')?.classList.toggle('done', completed);
    try {
      await api(`/api/tasks/${id}`, { method:'PATCH', body: { completed } });
      if (completed) {
        if (localStorage.getItem('sound') !== 'off') playDing();
        toast('Nice! Task completed 🎯', 'success');
      } else {
        toast('Marked as pending', 'info');
      }
      checkAllDone();
    } catch (err) { toast(err.message, 'danger'); e.target.checked = !completed; }
    finally { setTimeout(() => item.classList.remove('completing'), 300); }
  });

  function checkAllDone(){
    const items = $$('.task-item');
    if (items.length && items.every(i => i.querySelector('.task-check').checked)) {
      if (window.confetti) confetti({ particleCount: 160, spread: 90, origin: { y: .6 } });
      toast('All tasks completed! 🎉', 'success');
    }
  }

  // ---------- Drag & drop ----------
  const list = $('#taskList') || $('#todayList');
  if (list && window.Sortable) {
    Sortable.create(list, {
      animation: 180,
      handle: '.drag-handle',
      ghostClass: 'completing',
      onEnd: async () => {
        const order = $$('.task-item', list).map(i => i.dataset.id);
        try { await api('/api/tasks/reorder', { method:'POST', body: { order } }); }
        catch (err) { toast(err.message, 'danger'); }
      }
    });
  }

  // ---------- Search ----------
  const search = $('#globalSearch');
  search?.addEventListener('input', () => {
    const q = search.value.toLowerCase();
    $$('.task-item').forEach(i => {
      const text = i.querySelector('.task-title')?.textContent.toLowerCase() || '';
      i.style.display = text.includes(q) ? '' : 'none';
    });
  });
  search?.addEventListener('keydown', e => { if (e.key === 'Enter') { window.location = `/tasks?q=${encodeURIComponent(search.value)}`; }});

  // ---------- Voice input ----------
  $('#voiceBtn')?.addEventListener('click', () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return toast('Voice input not supported in this browser', 'danger');
    const rec = new SR(); rec.lang = 'en-US'; rec.start();
    toast('Listening… 🎙️', 'info');
    rec.onresult = (ev) => { $('#f-title').value = ev.results[0][0].transcript; toast('Got it!','success'); };
    rec.onerror = () => toast('Could not capture voice','danger');
  });

  // ---------- Pomodoro ----------
  const pomoTimeEl = $('#pomoTime');
  const pomoModeEl = $('#pomoMode');
  let pomoSeconds = 25*60, pomoTimer = null, pomoMode = 'Focus';
  const renderPomo = () => {
    const m = String(Math.floor(pomoSeconds/60)).padStart(2,'0');
    const s = String(pomoSeconds%60).padStart(2,'0');
    if (pomoTimeEl) pomoTimeEl.textContent = `${m}:${s}`;
  };
  const startPomo = () => {
    if (pomoTimer) return;
    pomoTimer = setInterval(() => {
      pomoSeconds--;
      if (pomoSeconds <= 0) {
        clearInterval(pomoTimer); pomoTimer = null;
        playDing(); if (window.confetti) confetti({ particleCount: 100, spread: 70 });
        toast(`${pomoMode} session complete!`, 'success');
        pomoMode = pomoMode === 'Focus' ? 'Break' : 'Focus';
        if (pomoModeEl) pomoModeEl.textContent = pomoMode;
        pomoSeconds = pomoMode === 'Focus' ? 25*60 : 5*60;
      }
      renderPomo();
    }, 1000);
  };
  $('#pomoStart')?.addEventListener('click', startPomo);
  $('#pomoPause')?.addEventListener('click', () => { clearInterval(pomoTimer); pomoTimer = null; });
  $('#pomoReset')?.addEventListener('click', () => { clearInterval(pomoTimer); pomoTimer = null; pomoSeconds = 25*60; pomoMode='Focus'; if (pomoModeEl) pomoModeEl.textContent = pomoMode; renderPomo(); });
  renderPomo();

  // ---------- Sound ----------
  const soundToggle = $('#soundToggle');
  if (soundToggle) {
    soundToggle.checked = localStorage.getItem('sound') !== 'off';
    soundToggle.addEventListener('change', () => localStorage.setItem('sound', soundToggle.checked ? 'on' : 'off'));
  }
  function playDing(){
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const o = ctx.createOscillator(); const g = ctx.createGain();
      o.connect(g); g.connect(ctx.destination);
      o.type = 'sine'; o.frequency.setValueAtTime(880, ctx.currentTime);
      o.frequency.exponentialRampToValueAtTime(440, ctx.currentTime + 0.25);
      g.gain.setValueAtTime(0.15, ctx.currentTime);
      g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.3);
      o.start(); o.stop(ctx.currentTime + 0.3);
    } catch (e) {}
  }

  // ---------- Notifications ----------
  $('#enableNotif')?.addEventListener('click', async () => {
    if (!('Notification' in window)) return toast('Notifications unsupported','danger');
    const p = await Notification.requestPermission();
    toast(p === 'granted' ? 'Notifications enabled 🔔' : 'Notifications blocked', p==='granted'?'success':'danger');
  });

  // ---------- Keyboard shortcuts ----------
  document.addEventListener('keydown', (e) => {
    if (['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)) return;
    if (e.key === 'n' || e.key === 'N') { e.preventDefault(); taskModal?.show(); }
    if (e.key === '/') { e.preventDefault(); search?.focus(); }
    if (e.key === 't' || e.key === 'T') { toggleTheme(); }
    if (e.key === 'p' || e.key === 'P') { startPomo(); }
  });

  // Auto-dismiss flash messages
  $$('.toast-flash').forEach(el => setTimeout(() => { el.style.opacity = 0; el.style.transition='opacity .4s'; setTimeout(()=>el.remove(),400); }, 2800));
})();
