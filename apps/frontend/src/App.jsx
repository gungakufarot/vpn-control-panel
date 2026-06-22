import React, { useEffect, useState, startTransition } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

const API_BASE = import.meta.env.VITE_API_BASE_URL || (window.location.hostname.endsWith('ulukman.top') ? 'https://api.ulukman.top' : 'http://localhost');

const navItems = [
  ['dashboard', 'Дашборд'],
  ['clients', 'Клиенты'],
  ['sites', 'Объекты'],
  ['channels', 'Интернет-каналы'],
  ['routers', 'Роутеры'],
  ['stealthsurf', 'StealthSurf'],
  ['vpn', 'VPN Configs'],
  ['enrollment', 'Enrollment Tokens'],
  ['backups', 'Backups'],
  ['logs', 'Logs'],
];

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    const message = data?.detail || response.statusText;
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message));
  }
  return data;
}

function Field({ label, value, onChange, type = 'text', placeholder = '', children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children || <input type={type} value={value || ''} placeholder={placeholder} onChange={(event) => onChange(event.target.value)} />}
    </label>
  );
}

function SelectField({ label, value, onChange, options, placeholder = 'Выбрать' }) {
  return (
    <Field label={label}>
      <select value={value || ''} onChange={(event) => onChange(event.target.value)}>
        <option value="">{placeholder}</option>
        {options.map((item) => (
          <option key={item.id || item.value} value={item.id || item.value}>{item.name || item.label || item.code || item.title || item.email}</option>
        ))}
      </select>
    </Field>
  );
}

function Badge({ children, tone = 'neutral' }) {
  return <span className={`badge ${tone}`}>{children || 'unknown'}</span>;
}

function Login({ onLogin }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      const data = await api('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
      onLogin(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-screen">
      <section className="login-hero">
        <p className="eyebrow">VPN Control Panel</p>
        <h1>Центр управления роутерами и VPN-конфигами</h1>
        <p>Phase 2: реальная авторизация, CRUD, StealthSurf sync и enrollment без изменений OpenWrt/Podkop.</p>
      </section>
      <form className="login-card" onSubmit={submit}>
        <h2>Вход администратора</h2>
        <Field label="Email" value={email} onChange={setEmail} type="email" />
        <Field label="Пароль" value={password} onChange={setPassword} type="password" />
        {error && <p className="error">{error}</p>}
        <button disabled={loading}>{loading ? 'Проверка...' : 'Войти'}</button>
      </form>
    </main>
  );
}

function Dashboard({ status, backupStatus, clients, channels, routers, vpnConfigs, accounts }) {
  const podkopMissing = routers.filter((router) => router.status === 'podkop_missing').length;
  const onlineRouters = routers.filter((router) => ['online', 'active', 'waiting_config'].includes(router.status)).length;
  const unassignedChannels = channels.filter((channel) => !channel.assigned_vpn_config_id).length;
  const expiredConfigs = vpnConfigs.filter((config) => config.status === 'expired').length;
  const stealthError = accounts.some((account) => ['error', 'unauthorized'].includes(account.api_status));

  return (
    <section className="page-grid">
      <div className="stat-card"><span>Клиенты</span><strong>{clients.length}</strong></div>
      <div className="stat-card"><span>Интернет-каналы</span><strong>{channels.length}</strong></div>
      <div className="stat-card"><span>Роутеры онлайн</span><strong>{onlineRouters}</strong></div>
      <div className="stat-card"><span>Podkop отсутствует</span><strong>{podkopMissing}</strong></div>
      <div className="stat-card"><span>VPN Configs</span><strong>{vpnConfigs.length}</strong></div>
      <div className="stat-card"><span>StealthSurf accounts</span><strong>{accounts.length}</strong></div>

      <article className="panel wide">
        <h2>Системный статус</h2>
        <div className="status-row"><span>Backend</span><Badge tone={status?.status === 'ok' ? 'ok' : 'danger'}>{status?.status}</Badge></div>
        <div className="status-row"><span>PostgreSQL</span><Badge tone={status?.database === 'ok' ? 'ok' : 'danger'}>{status?.database}</Badge></div>
        <div className="status-row"><span>Redis</span><Badge tone={status?.redis === 'ok' ? 'ok' : 'danger'}>{status?.redis}</Badge></div>
        <div className="status-row"><span>Backup</span><Badge tone={backupStatus?.status === 'ready' ? 'ok' : 'warn'}>{backupStatus?.status}</Badge></div>
      </article>

      <article className="panel wide">
        <h2>Критические предупреждения</h2>
        <div className="alerts">
          {backupStatus?.status !== 'ready' && <Badge tone="warn">Backup не настроен полностью</Badge>}
          {stealthError && <Badge tone="danger">StealthSurf API error</Badge>}
          {podkopMissing > 0 && <Badge tone="warn">Router podkop_missing</Badge>}
          {expiredConfigs > 0 && <Badge tone="danger">Config expired</Badge>}
          {unassignedChannels > 0 && <Badge tone="warn">Internet channel without VPN config</Badge>}
          {!stealthError && podkopMissing === 0 && expiredConfigs === 0 && unassignedChannels === 0 && <Badge tone="ok">Нет критических предупреждений</Badge>}
        </div>
      </article>
    </section>
  );
}

function ClientsPage({ clients, reload }) {
  const [form, setForm] = useState({ name: '', type: 'unknown', status: 'active', phone: '', telegram: '', email: '', notes: '' });

  async function create(event) {
    event.preventDefault();
    await api('/api/clients', { method: 'POST', body: JSON.stringify(form) });
    setForm({ name: '', type: 'unknown', status: 'active', phone: '', telegram: '', email: '', notes: '' });
    reload();
  }

  return (
    <section className="split">
      <form className="panel form" onSubmit={create}>
        <h2>Новый клиент</h2>
        <Field label="Имя" value={form.name} onChange={(name) => setForm({ ...form, name })} />
        <SelectField label="Тип" value={form.type} onChange={(type) => setForm({ ...form, type })} options={[{ value: 'person', label: 'person' }, { value: 'organization', label: 'organization' }, { value: 'unknown', label: 'unknown' }]} />
        <Field label="Телефон" value={form.phone} onChange={(phone) => setForm({ ...form, phone })} />
        <Field label="Telegram" value={form.telegram} onChange={(telegram) => setForm({ ...form, telegram })} />
        <Field label="Email" value={form.email} onChange={(email) => setForm({ ...form, email })} />
        <button>Создать</button>
      </form>
      <article className="panel table-panel">
        <h2>Клиенты</h2>
        <table><thead><tr><th>Name</th><th>Status</th><th>Sites</th><th>Channels</th><th>Routers</th></tr></thead><tbody>
          {clients.map((client) => <tr key={client.id}><td>{client.name}</td><td><Badge tone="ok">{client.status}</Badge></td><td>{client.sites_count}</td><td>{client.internet_channels_count}</td><td>{client.routers_count}</td></tr>)}
        </tbody></table>
      </article>
    </section>
  );
}

function SitesPage({ clients, sites, reload }) {
  const [form, setForm] = useState({ client_id: '', name: '', type: 'home', city: '', address_note: '', status: 'active' });

  async function create(event) {
    event.preventDefault();
    await api(`/api/clients/${form.client_id}/sites`, { method: 'POST', body: JSON.stringify(form) });
    setForm({ client_id: form.client_id, name: '', type: 'home', city: '', address_note: '', status: 'active' });
    reload();
  }

  return (
    <section className="split">
      <form className="panel form" onSubmit={create}>
        <h2>Новый объект</h2>
        <SelectField label="Клиент" value={form.client_id} onChange={(client_id) => setForm({ ...form, client_id })} options={clients} />
        <Field label="Название" value={form.name} onChange={(name) => setForm({ ...form, name })} />
        <SelectField label="Тип" value={form.type} onChange={(type) => setForm({ ...form, type })} options={['home', 'office', 'branch', 'warehouse', 'other'].map((value) => ({ value, label: value }))} />
        <Field label="Город" value={form.city} onChange={(city) => setForm({ ...form, city })} />
        <Field label="Адрес/заметка" value={form.address_note} onChange={(address_note) => setForm({ ...form, address_note })} />
        <button disabled={!form.client_id}>Создать</button>
      </form>
      <TablePanel title="Объекты" headers={['Название', 'Клиент', 'Тип', 'Город', 'Статус']} rows={sites.map((site) => [site.name, site.client_name, site.type, site.city, <Badge key={site.id}>{site.status}</Badge>])} />
    </section>
  );
}

function ChannelsPage({ clients, sites, channels, vpnConfigs, reload }) {
  const [form, setForm] = useState({ client_id: '', site_id: '', code: '', label: '', provider_name: '', wan_label: '', status: 'active' });

  async function create(event) {
    event.preventDefault();
    await api('/api/internet-channels', { method: 'POST', body: JSON.stringify(form) });
    setForm({ client_id: form.client_id, site_id: form.site_id, code: '', label: '', provider_name: '', wan_label: '', status: 'active' });
    reload();
  }

  async function assign(channelId, configId) {
    await api(`/api/internet-channels/${channelId}/assign-vpn-config`, { method: 'POST', body: JSON.stringify({ vpn_config_id: configId }) });
    reload();
  }

  return (
    <section className="stack">
      <form className="panel form horizontal" onSubmit={create}>
        <h2>Новый интернет-канал</h2>
        <SelectField label="Клиент" value={form.client_id} onChange={(client_id) => setForm({ ...form, client_id })} options={clients} />
        <SelectField label="Объект" value={form.site_id} onChange={(site_id) => setForm({ ...form, site_id })} options={sites.filter((site) => !form.client_id || site.client_id === form.client_id)} />
        <Field label="Code" value={form.code} onChange={(code) => setForm({ ...form, code })} placeholder="home-wan1" />
        <Field label="Provider" value={form.provider_name} onChange={(provider_name) => setForm({ ...form, provider_name })} />
        <Field label="WAN label" value={form.wan_label} onChange={(wan_label) => setForm({ ...form, wan_label })} />
        <button>Создать</button>
      </form>
      <article className="panel table-panel">
        <h2>Интернет-каналы</h2>
        <table><thead><tr><th>Code</th><th>Client</th><th>Site</th><th>Provider</th><th>External IP</th><th>VPN Config</th><th>Routers</th><th>Status</th><th>Assign</th></tr></thead><tbody>
          {channels.map((channel) => (
            <tr key={channel.id}>
              <td>{channel.code}</td><td>{channel.client_name}</td><td>{channel.site_name}</td><td>{channel.provider_name}</td><td>{channel.current_external_ip}</td>
              <td>{channel.vpn_config_title || <Badge tone="warn">not assigned</Badge>}</td><td>{channel.routers_count}</td><td><Badge>{channel.status}</Badge></td>
              <td><select defaultValue="" onChange={(event) => event.target.value && assign(channel.id, event.target.value)}><option value="">Assign</option>{vpnConfigs.filter((config) => !config.assigned_internet_channel_id || config.assigned_internet_channel_id === channel.id).map((config) => <option key={config.id} value={config.id}>{config.title}</option>)}</select></td>
            </tr>
          ))}
        </tbody></table>
      </article>
    </section>
  );
}

function RoutersPage({ routers }) {
  return <TablePanel title="Роутеры" headers={['Name', 'Client', 'Site', 'Internet Channel', 'Model', 'OpenWrt', 'Agent', 'External IP', 'Status', 'Last seen']} rows={routers.map((router) => [router.name || router.hostname, router.client_name, router.site_name, router.internet_channel_code, router.model, router.openwrt_version, router.agent_version, router.current_external_ip, <Badge key={router.id} tone={router.status === 'podkop_missing' ? 'warn' : 'neutral'}>{router.status}</Badge>, router.last_seen_at])} />;
}

function StealthSurfPage({ clients, accounts, reload }) {
  const [form, setForm] = useState({ label: '', owner_type: 'my_account', owner_client_id: '', api_base_url: 'https://api.stealthsurf.net', api_key: '', renewal_responsible: 'me', payment_flow: 'client_pays_me' });
  const [result, setResult] = useState('');

  async function create(event) {
    event.preventDefault();
    await api('/api/stealthsurf/accounts', { method: 'POST', body: JSON.stringify(form) });
    setForm({ ...form, label: '', api_key: '' });
    reload();
  }
  async function action(path) {
    const data = await api(path, { method: 'POST', body: JSON.stringify({}) });
    setResult(JSON.stringify(data));
    reload();
  }

  return (
    <section className="split">
      <form className="panel form" onSubmit={create}>
        <h2>Добавить StealthSurf account</h2>
        <Field label="Label" value={form.label} onChange={(label) => setForm({ ...form, label })} />
        <SelectField label="Owner type" value={form.owner_type} onChange={(owner_type) => setForm({ ...form, owner_type })} options={[{ value: 'my_account', label: 'my_account' }, { value: 'client_account', label: 'client_account' }]} />
        <SelectField label="Owner client" value={form.owner_client_id} onChange={(owner_client_id) => setForm({ ...form, owner_client_id })} options={clients} placeholder="Без клиента" />
        <Field label="API base URL" value={form.api_base_url} onChange={(api_base_url) => setForm({ ...form, api_base_url })} />
        <Field label="API key" value={form.api_key} onChange={(api_key) => setForm({ ...form, api_key })} type="password" />
        <button>Сохранить encrypted</button>
        {result && <pre>{result}</pre>}
      </form>
      <article className="panel table-panel">
        <h2>StealthSurf accounts</h2>
        <table><thead><tr><th>Label</th><th>Owner</th><th>Status</th><th>Last sync</th><th>Key</th><th>Actions</th></tr></thead><tbody>
          {accounts.map((account) => <tr key={account.id}><td>{account.label}</td><td>{account.owner_type}</td><td><Badge tone={account.api_status === 'ok' ? 'ok' : account.api_status === 'error' ? 'danger' : 'neutral'}>{account.api_status}</Badge></td><td>{account.last_sync_at}</td><td>{account.api_key_masked}</td><td><button className="small" onClick={() => action(`/api/stealthsurf/accounts/${account.id}/test`)}>Test API</button><button className="small" onClick={() => action(`/api/stealthsurf/accounts/${account.id}/sync`)}>Sync configs</button></td></tr>)}
        </tbody></table>
      </article>
    </section>
  );
}

function VpnConfigsPage({ vpnConfigs, channels, reload }) {
  const [manual, setManual] = useState({ title: '', protocol: 'vless', connection_url: '' });
  const [revealed, setRevealed] = useState('');
  async function createManual(event) {
    event.preventDefault();
    await api('/api/vpn-configs/manual', { method: 'POST', body: JSON.stringify(manual) });
    setManual({ title: '', protocol: 'vless', connection_url: '' });
    reload();
  }
  async function reveal(id) {
    const data = await api(`/api/vpn-configs/${id}/reveal`, { method: 'POST', body: JSON.stringify({}) });
    setRevealed(data.connection_url);
  }
  return (
    <section className="stack">
      <form className="panel form horizontal" onSubmit={createManual}>
        <h2>Manual VPN link</h2>
        <Field label="Title" value={manual.title} onChange={(title) => setManual({ ...manual, title })} />
        <Field label="Protocol" value={manual.protocol} onChange={(protocol) => setManual({ ...manual, protocol })} />
        <Field label="connection_url" value={manual.connection_url} onChange={(connection_url) => setManual({ ...manual, connection_url })} type="password" />
        <button>Create encrypted</button>
      </form>
      {revealed && <article className="panel danger-zone"><h3>Full URL revealed</h3><code>{revealed}</code></article>}
      <article className="panel table-panel">
        <h2>VPN Configs</h2>
        <table><thead><tr><th>Title</th><th>Source</th><th>ID</th><th>Protocol</th><th>Location</th><th>Server</th><th>Expires</th><th>Assigned channel</th><th>Status</th><th>URL</th><th>Actions</th></tr></thead><tbody>
          {vpnConfigs.map((config) => <tr key={config.id}><td>{config.title}</td><td>{config.source_type}</td><td>{config.stealthsurf_config_id}</td><td>{config.protocol}</td><td>{config.location_id}</td><td>{config.server_id}</td><td>{config.expires_at}</td><td>{config.assigned_channel_code}</td><td><Badge>{config.status}</Badge></td><td>{config.connection_url_masked}</td><td><button className="small" onClick={() => reveal(config.id)}>Reveal URL</button><select defaultValue="" onChange={(event) => event.target.value && api(`/api/vpn-configs/${config.id}/assign-channel`, { method: 'POST', body: JSON.stringify({ internet_channel_id: event.target.value }) }).then(reload)}><option value="">Assign</option>{channels.map((channel) => <option key={channel.id} value={channel.id}>{channel.code}</option>)}</select></td></tr>)}
        </tbody></table>
      </article>
    </section>
  );
}

function EnrollmentPage({ clients, sites, channels, tokens, reload }) {
  const [form, setForm] = useState({ client_id: '', site_id: '', internet_channel_id: '', expires_in_hours: 24, notes: '' });
  const [command, setCommand] = useState('');
  async function create(event) {
    event.preventDefault();
    const data = await api('/api/enrollment-tokens', { method: 'POST', body: JSON.stringify(form) });
    setCommand(data.command);
    reload();
  }
  return (
    <section className="split">
      <form className="panel form" onSubmit={create}>
        <h2>Generate router enrollment command</h2>
        <SelectField label="Client" value={form.client_id} onChange={(client_id) => setForm({ ...form, client_id })} options={clients} />
        <SelectField label="Site" value={form.site_id} onChange={(site_id) => setForm({ ...form, site_id })} options={sites.filter((site) => !form.client_id || site.client_id === form.client_id)} />
        <SelectField label="Internet Channel" value={form.internet_channel_id} onChange={(internet_channel_id) => setForm({ ...form, internet_channel_id })} options={channels.filter((channel) => !form.site_id || channel.site_id === form.site_id)} />
        <Field label="Expires hours" value={form.expires_in_hours} onChange={(expires_in_hours) => setForm({ ...form, expires_in_hours })} type="number" />
        <button>Generate command</button>
        {command && <code className="command">{command}</code>}
      </form>
      <TablePanel title="Enrollment Tokens" headers={['Client', 'Site', 'Channel', 'Status', 'Expires', 'Used']} rows={tokens.map((token) => [token.client_name, token.site_name, token.internet_channel_code, <Badge key={token.id}>{token.status}</Badge>, token.expires_at, token.used_at])} />
    </section>
  );
}

function BackupsPage({ backupStatus }) {
  return (
    <section className="panel readable">
      <h2>Backups</h2>
      <div className="status-row"><span>rclone installed</span><Badge tone={backupStatus?.rclone_installed ? 'ok' : 'danger'}>{String(backupStatus?.rclone_installed)}</Badge></div>
      <div className="status-row"><span>gdrive remote configured</span><Badge tone={backupStatus?.gdrive_remote_configured ? 'ok' : 'warn'}>{String(backupStatus?.gdrive_remote_configured)}</Badge></div>
      <div className="status-row"><span>restic installed</span><Badge tone={backupStatus?.restic_installed ? 'ok' : 'warn'}>{String(backupStatus?.restic_installed)}</Badge></div>
      <div className="status-row"><span>RESTIC_PASSWORD present</span><Badge tone={backupStatus?.restic_password_present ? 'ok' : 'warn'}>{String(backupStatus?.restic_password_present)}</Badge></div>
      <div className="status-row"><span>restic repository initialized</span><Badge tone={backupStatus?.restic_repository_initialized ? 'ok' : 'warn'}>{String(backupStatus?.restic_repository_initialized)}</Badge></div>
      <div className="status-row"><span>broken repository detected</span><Badge tone={backupStatus?.restic_broken_repository ? 'danger' : 'ok'}>{String(backupStatus?.restic_broken_repository)}</Badge></div>
      <div className="status-row"><span>Status</span><Badge tone={backupStatus?.status === 'ready' ? 'ok' : 'warn'}>{backupStatus?.status}</Badge></div>
      <div className="status-row"><span>Google Drive total</span><strong>{backupStatus?.quota_total || 'unknown'}</strong></div>
      <div className="status-row"><span>Google Drive free</span><strong>{backupStatus?.quota_free || 'unknown'}</strong></div>
      <div className="status-row"><span>Last snapshot</span><strong>{backupStatus?.last_snapshot_id || 'none'}</strong></div>
      <div className="status-row"><span>Last backup</span><strong>{backupStatus?.last_backup?.status || 'none'}</strong></div>
      {backupStatus?.restic_error && <p className="error">restic: {backupStatus.restic_error}</p>}
      <h3>Google Drive about</h3>
      <pre>{backupStatus?.remote_about || 'Нет данных'}</pre>
      <h3>Если OAuth отсутствует</h3>
      <ol>
        <li>SSH на сервер: ssh root@185.244.163.242</li>
        <li>Запустить: rclone config</li>
        <li>Создать remote gdrive</li>
        <li>Открыть OAuth URL и вставить код</li>
        <li>Проверить: rclone lsd gdrive:</li>
      </ol>
    </section>
  );
}

function LogsPage({ logs }) {
  return <TablePanel title="Audit Logs" headers={['Action', 'Entity', 'Metadata', 'IP', 'Created']} rows={logs.map((log) => [log.action, `${log.entity_type || ''} ${log.entity_id || ''}`, JSON.stringify(log.metadata_json || {}), log.ip_address, log.created_at])} />;
}

function TablePanel({ title, headers, rows }) {
  return (
    <article className="panel table-panel">
      <h2>{title}</h2>
      <table><thead><tr>{headers.map((header) => <th key={header}>{header}</th>)}</tr></thead><tbody>{rows.map((row, index) => <tr key={index}>{row.map((cell, cellIndex) => <td key={cellIndex}>{cell}</td>)}</tr>)}</tbody></table>
    </article>
  );
}

function App() {
  const [user, setUser] = useState(null);
  const [page, setPage] = useState('dashboard');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [data, setData] = useState({ clients: [], sites: [], channels: [], routers: [], accounts: [], vpnConfigs: [], tokens: [], logs: [], status: null, backupStatus: null });

  async function loadAll() {
    setError('');
    const status = await api('/api/system/status');
    const [clients, sites, channels, routers, accounts, vpnConfigs, tokens, backupStatus, logs] = await Promise.all([
      api('/api/clients'),
      api('/api/sites'),
      api('/api/internet-channels'),
      api('/api/routers'),
      api('/api/stealthsurf/accounts'),
      api('/api/vpn-configs'),
      api('/api/enrollment-tokens'),
      api('/api/backups/status'),
      api('/api/audit-logs'),
    ]);
    setData({ clients, sites, channels, routers, accounts, vpnConfigs, tokens, backupStatus, logs, status });
  }

  useEffect(() => {
    api('/api/auth/me')
      .then((result) => {
        setUser(result.user);
        return loadAll();
      })
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  async function logout() {
    await api('/api/auth/logout', { method: 'POST', body: JSON.stringify({}) });
    setUser(null);
  }

  function switchPage(nextPage) {
    startTransition(() => setPage(nextPage));
  }

  if (loading) return <div className="loading">Загрузка...</div>;
  if (!user) return <Login onLogin={(loggedUser) => { setUser(loggedUser); loadAll().catch((err) => setError(err.message)); }} />;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span>VPN</span><strong>Control Panel</strong></div>
        <nav>{navItems.map(([key, label]) => <button key={key} className={page === key ? 'active' : ''} onClick={() => switchPage(key)}>{label}</button>)}</nav>
      </aside>
      <main className="content">
        <header className="topbar">
          <div><p className="eyebrow">Phase 2</p><h1>{navItems.find(([key]) => key === page)?.[1]}</h1></div>
          <div className="userbox"><span>{user.email}</span><button className="small" onClick={() => loadAll().catch((err) => setError(err.message))}>Refresh</button><button className="small" onClick={logout}>Logout</button></div>
        </header>
        {error && <p className="error">{error}</p>}
        {page === 'dashboard' && <Dashboard status={data.status} backupStatus={data.backupStatus} clients={data.clients} channels={data.channels} routers={data.routers} vpnConfigs={data.vpnConfigs} accounts={data.accounts} />}
        {page === 'clients' && <ClientsPage clients={data.clients} reload={loadAll} />}
        {page === 'sites' && <SitesPage clients={data.clients} sites={data.sites} reload={loadAll} />}
        {page === 'channels' && <ChannelsPage clients={data.clients} sites={data.sites} channels={data.channels} vpnConfigs={data.vpnConfigs} reload={loadAll} />}
        {page === 'routers' && <RoutersPage routers={data.routers} />}
        {page === 'stealthsurf' && <StealthSurfPage clients={data.clients} accounts={data.accounts} reload={loadAll} />}
        {page === 'vpn' && <VpnConfigsPage vpnConfigs={data.vpnConfigs} channels={data.channels} reload={loadAll} />}
        {page === 'enrollment' && <EnrollmentPage clients={data.clients} sites={data.sites} channels={data.channels} tokens={data.tokens} reload={loadAll} />}
        {page === 'backups' && <BackupsPage backupStatus={data.backupStatus} />}
        {page === 'logs' && <LogsPage logs={data.logs} />}
      </main>
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);
