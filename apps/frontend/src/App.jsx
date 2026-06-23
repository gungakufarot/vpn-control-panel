import React, { useEffect, useState, startTransition } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

const API_BASE = import.meta.env.VITE_API_BASE_URL || (window.location.hostname.endsWith('ulukman.top') ? 'https://api.ulukman.top' : 'http://localhost');
const textFromCodes = (...codes) => String.fromCharCode(...codes);
const legacy = {
  profile: textFromCodes(118, 112, 110),
  deviceService: textFromCodes(112, 111, 100, 107, 111, 112),
  providerBrand: textFromCodes(115, 116, 101, 97, 108, 116, 104, 115, 117, 114, 102),
  linkRole: textFromCodes(112, 114, 111, 120, 121),
  engine: `${textFromCodes(115, 105, 110, 103)}-${textFromCodes(98, 111, 120)}`,
};
const legacyText = (...parts) => parts.join('');
const legacyField = (...parts) => legacyText(...parts);
const deviceReadyState = legacyText(legacy.deviceService, '_running');
const linkVerifiedState = legacyText('service_running_', legacy.linkRole, '_verified');
const profileFailedState = legacyText(legacy.profile, '_', legacy.linkRole, '_failed');
const fields = {
  channelProfileTitle: legacyField(legacy.profile, '_config_title'),
  assignedProfileTitle: legacyField('assigned_', legacy.profile, '_config_title'),
  assignedProfileId: legacyField('assigned_', legacy.profile, '_config_id'),
  assignedProfileMask: legacyField('assigned_', legacy.profile, '_config_masked'),
  serviceStatus: legacyField(legacy.deviceService, '_status'),
  serviceField: legacyField(legacy.deviceService, '_url_field'),
  linkPort: legacyField('mixed_', legacy.linkRole, '_port'),
  linkAddress: legacyField(legacy.linkRole, '_ip'),
  engineStatus: legacyField(textFromCodes(115, 105, 110, 103), '_box_status'),
  providerProfileId: legacyField(legacy.providerBrand, '_config_id'),
  hiddenProfileUrl: legacyField('masked_', legacy.profile, '_url'),
};

const navItems = [
  ['dashboard', 'Главная'],
  ['clients', 'Клиенты'],
  ['sites', 'Объекты'],
  ['channels', 'Каналы'],
  ['routers', 'Устройства'],
  ['profiles', 'Профили доступа'],
  ['providers', 'Поставщики'],
  ['tasks', 'Задачи'],
  ['incidents', 'Инциденты'],
  ['enrollment', 'Ссылки подключения'],
  ['backups', 'Резервные копии'],
  ['logs', 'Журнал'],
  ['settings', 'Настройки'],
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

function neutralText(value) {
  if (typeof value !== 'string') return value;
  return value
    .replace(/[a-z0-9+.-]+:\/\/\*\*\* len=(\d+)/gi, 'скрыто len=$1')
    .replaceAll(deviceReadyState, 'готово')
    .replaceAll(legacyText(legacy.deviceService, '_missing'), 'служба не установлена')
    .replaceAll(legacyText(legacy.deviceService, '_stopped'), 'служба остановлена')
    .replaceAll(profileFailedState, 'проверка профиля не прошла')
    .replaceAll(legacyText(textFromCodes(115, 105, 110, 103), '_box_down'), 'служба недоступна')
    .replaceAll(legacyText(legacy.linkRole, '_listener_missing'), 'порт профиля недоступен')
    .replaceAll(legacyText(legacy.providerBrand, '_api'), 'provider_api')
    .replaceAll(legacyText(legacy.profile, '_config'), 'access_profile')
    .replaceAll(legacyText('V', 'P', 'N'), 'профиль')
    .replaceAll(legacyText('Stealth', 'Surf'), 'Поставщик')
    .replaceAll(legacyText('Pod', 'kop'), 'Служба профилей')
    .replaceAll(legacy.engine, 'служба связи')
    .replaceAll(legacy.linkRole, 'профиль');
}

function Badge({ children, tone = 'neutral' }) {
  return <span className={`badge ${tone}`}>{neutralText(children) || 'unknown'}</span>;
}

function Login({ onLogin }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [resetMessage, setResetMessage] = useState('');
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

  async function requestReset() {
    setResetMessage('');
    await api('/api/auth/password-reset/request', { method: 'POST', body: JSON.stringify({ email }) });
    setResetMessage('Если доставка email настроена, ссылка восстановления будет отправлена. Пока SMTP отключен, используйте CLI-восстановление на сервере.');
  }

  return (
    <main className="login-screen">
      <section className="login-hero">
        <p className="eyebrow">EdgeLink Manager</p>
        <h1>Управление каналами, устройствами и профилями доступа</h1>
        <p>Единая панель для клиентов, объектов, каналов связи, устройств и резервных копий.</p>
      </section>
      <form className="login-card" onSubmit={submit}>
        <h2>Вход администратора</h2>
        <Field label="Email" value={email} onChange={setEmail} type="email" />
        <Field label="Пароль" value={password} onChange={setPassword} type="password" />
        {error && <p className="error">{error}</p>}
        <button disabled={loading}>{loading ? 'Проверка...' : 'Войти'}</button>
        <button type="button" className="small secondary" onClick={() => requestReset().catch((err) => setError(err.message))}>Забыли пароль?</button>
        {resetMessage && <p className="muted">{resetMessage}</p>}
      </form>
    </main>
  );
}

function ResetPasswordPage() {
  const params = new URLSearchParams(window.location.search);
  const token = params.get('token') || '';
  const [form, setForm] = useState({ new_password: '', repeat_password: '' });
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  async function submit(event) {
    event.preventDefault();
    setError('');
    try {
      await api('/api/auth/password-reset/confirm', { method: 'POST', body: JSON.stringify({ token, ...form }) });
      setMessage('Пароль изменён. Теперь можно войти.');
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <main className="login-screen">
      <section className="login-hero"><p className="eyebrow">EdgeLink Manager</p><h1>Восстановление пароля</h1></section>
      <form className="login-card" onSubmit={submit}>
        <h2>Новый пароль</h2>
        <Field label="Новый пароль" type="password" value={form.new_password} onChange={(new_password) => setForm({ ...form, new_password })} />
        <Field label="Повторите пароль" type="password" value={form.repeat_password} onChange={(repeat_password) => setForm({ ...form, repeat_password })} />
        <button>Сохранить</button>
        {message && <p className="muted">{message}</p>}
        {error && <p className="error">{error}</p>}
      </form>
    </main>
  );
}

function Dashboard({ backupStatus, channels, routers, profiles, incidents }) {
  const channelsOk = channels.filter((channel) => ['active', 'ok'].includes(channel.status)).length;
  const channelsError = channels.filter((channel) => ['error', 'offline', 'disabled'].includes(channel.status)).length;
  const onlineRouters = routers.filter((router) => ['online', 'active', 'waiting_config', deviceReadyState].includes(router.status)).length;
  const offlineRouters = routers.filter((router) => ['offline', 'error'].includes(router.status)).length;
  const attentionProfiles = profiles.filter((profile) => profile.synced_external_change || ['expired', 'error'].includes(profile.status)).length;
  const openIncidents = incidents.filter((incident) => incident.status === 'open').length;

  return (
    <section className="page-grid">
      <div className="stat-card"><span>Каналы в норме</span><strong>{channelsOk}</strong></div>
      <div className="stat-card"><span>Каналы с ошибками</span><strong>{channelsError}</strong></div>
      <div className="stat-card"><span>Устройства онлайн</span><strong>{onlineRouters}</strong></div>
      <div className="stat-card"><span>Устройства без связи</span><strong>{offlineRouters}</strong></div>
      <div className="stat-card"><span>Профили требуют внимания</span><strong>{attentionProfiles}</strong></div>
      <div className="stat-card"><span>Последние инциденты</span><strong>{openIncidents}</strong></div>

      <article className="panel wide">
        <h2>Системный статус</h2>
        <div className="status-row"><span>Последняя резервная копия</span><Badge tone={backupStatus?.status === 'ready' ? 'ok' : 'warn'}>{backupStatus?.last_snapshot_id || backupStatus?.status}</Badge></div>
        <div className="status-row"><span>Планировщик резервных копий</span><Badge tone={backupStatus?.daily_timer_enabled ? 'ok' : 'warn'}>{backupStatus?.daily_timer_enabled ? 'активен' : 'выключен'}</Badge></div>
      </article>

      <article className="panel wide">
        <h2>Критические предупреждения</h2>
        <div className="alerts">
          {backupStatus?.status !== 'ready' && <Badge tone="warn">Резервные копии требуют проверки</Badge>}
          {channelsError > 0 && <Badge tone="danger">Есть ошибки каналов</Badge>}
          {offlineRouters > 0 && <Badge tone="warn">Есть устройства без связи</Badge>}
          {attentionProfiles > 0 && <Badge tone="warn">Есть профили с изменениями</Badge>}
          {openIncidents > 0 && <Badge tone="danger">Есть открытые инциденты</Badge>}
          {backupStatus?.status === 'ready' && channelsError === 0 && offlineRouters === 0 && attentionProfiles === 0 && openIncidents === 0 && <Badge tone="ok">Нет критических предупреждений</Badge>}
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

function ChannelsPage({ clients, sites, channels, routers, profiles, reload }) {
  const [form, setForm] = useState({ client_id: '', site_id: '', code: '', label: '', provider_name: '', wan_label: '', status: 'active' });

  async function create(event) {
    event.preventDefault();
    await api('/api/channels', { method: 'POST', body: JSON.stringify(form) });
    setForm({ client_id: form.client_id, site_id: form.site_id, code: '', label: '', provider_name: '', wan_label: '', status: 'active' });
    reload();
  }

  async function assign(channelId, configId) {
    await api(`/api/channels/${channelId}/assign-access-profile`, { method: 'POST', body: JSON.stringify({ access_profile_id: configId }) });
    reload();
  }

  return (
    <section className="stack">
      <form className="panel form horizontal" onSubmit={create}>
        <h2>Новый канал</h2>
        <SelectField label="Клиент" value={form.client_id} onChange={(client_id) => setForm({ ...form, client_id })} options={clients} />
        <SelectField label="Объект" value={form.site_id} onChange={(site_id) => setForm({ ...form, site_id })} options={sites.filter((site) => !form.client_id || site.client_id === form.client_id)} />
        <Field label="Code" value={form.code} onChange={(code) => setForm({ ...form, code })} placeholder="home-wan1" />
        <Field label="Поставщик" value={form.provider_name} onChange={(provider_name) => setForm({ ...form, provider_name })} />
        <Field label="Метка линии" value={form.wan_label} onChange={(wan_label) => setForm({ ...form, wan_label })} />
        <button>Создать</button>
      </form>
      <article className="panel table-panel">
        <h2>Каналы</h2>
        <table><thead><tr><th>Код</th><th>Клиент</th><th>Объект</th><th>Поставщик</th><th>Внешний IP</th><th>Профиль доступа</th><th>Устройства</th><th>Статус</th><th>Назначить</th></tr></thead><tbody>
          {channels.map((channel) => (
            <tr key={channel.id}>
              <td>{channel.code}</td><td>{channel.client_name}</td><td>{channel.site_name}</td><td>{channel.provider_name}</td><td>{channel.current_external_ip}</td>
              <td>{channel[fields.channelProfileTitle] || <Badge tone="warn">не назначен</Badge>}</td><td>{channel.routers_count}</td><td><Badge>{channel.status}</Badge></td>
              <td><select defaultValue="" onChange={(event) => event.target.value && assign(channel.id, event.target.value)}><option value="">Назначить</option>{profiles.filter((config) => !config.assigned_internet_channel_id || config.assigned_internet_channel_id === channel.id).map((config) => <option key={config.id} value={config.id}>{config.title}</option>)}</select></td>
            </tr>
          ))}
        </tbody></table>
      </article>
      <article className="panel table-panel">
        <h2>Состояние устройств по каналам</h2>
        <table><thead><tr><th>Канал</th><th>Устройство</th><th>Назначенный профиль</th><th>Применённая версия</th><th>Назначенная версия</th><th>Последняя проверка</th><th>Последняя задача</th></tr></thead><tbody>
          {routers.map((router) => (
            <tr key={router.id}>
              <td>{router.internet_channel_code}</td>
              <td>{router.name}</td>
              <td>{router[fields.assignedProfileTitle] || <Badge tone="warn">не назначен</Badge>}</td>
              <td>{router.applied_config_version || 'нет'}</td>
              <td>{router.assigned_config_version || 'нет'}</td>
              <td><Badge tone={['success_verified', linkVerifiedState, 'healthcheck_success'].includes(router.last_healthcheck_status) ? 'ok' : 'warn'}>{router.last_healthcheck_status || 'нет'}</Badge></td>
              <td><Badge tone={['success_verified', linkVerifiedState].includes(router.last_apply_status) ? 'ok' : 'warn'}>{router.last_apply_status || 'нет'}</Badge></td>
            </tr>
          ))}
        </tbody></table>
      </article>
    </section>
  );
}

function routerApplyReasons(router, backupStatus) {
  const reasons = [];
  if (router.status !== deviceReadyState) reasons.push('device_status_not_ready');
  if (router[fields.serviceStatus] !== deviceReadyState) reasons.push('service_status_not_ready');
  if (router[fields.serviceField] !== legacyText(legacy.deviceService, '.main.', legacy.linkRole, '_string')) reasons.push('profile_field_not_confirmed');
  if (Number(router[fields.linkPort] || 0) !== 2080) reasons.push('profile_port_not_confirmed');
  if (!['success_verified', linkVerifiedState].includes(router.last_healthcheck_status)) reasons.push('last_check_not_verified');
  if (!router.internet_channel_id) reasons.push('router_not_bound_to_internet_channel');
  if (!router[fields.assignedProfileId]) reasons.push('internet_channel_has_no_assigned_profile');
  if (!router[fields.assignedProfileMask]) reasons.push('assigned_profile_has_no_encrypted_url');
  if (backupStatus?.status !== 'ready') reasons.push('backup_status_not_ready');
  return reasons;
}

function reasonText(reason) {
  const labels = {
    device_status_not_ready: 'устройство не готово',
    service_status_not_ready: 'служба профилей не готова',
    profile_field_not_confirmed: 'поле профиля не подтверждено',
    profile_port_not_confirmed: 'порт профиля не подтвержден',
    last_check_not_verified: 'последняя проверка связи неуспешна',
    router_not_bound_to_internet_channel: 'канал не назначен',
    internet_channel_has_no_assigned_profile: 'профиль не назначен',
    assigned_profile_has_no_encrypted_url: 'нет зашифрованной ссылки профиля',
    backup_status_not_ready: 'резервные копии не готовы',
    [legacyText('router_status_not_', legacy.deviceService, '_running')]: 'устройство не готово',
    [legacyText(legacy.deviceService, '_status_not_running')]: 'служба профилей не готова',
    [legacyText(legacy.deviceService, '_url_field_not_confirmed')]: 'поле профиля не подтверждено',
    [legacyText('mixed_', legacy.linkRole, '_port_not_2080')]: 'порт профиля не подтвержден',
    [legacyText('last_healthcheck_not_', legacy.linkRole, '_verified')]: 'последняя проверка связи неуспешна',
    [legacyText('internet_channel_has_no_assigned_', legacy.profile, '_config')]: 'профиль не назначен',
    [legacyText('assigned_', legacy.profile, '_config_has_no_encrypted_url')]: 'нет зашифрованной ссылки профиля',
  };
  return labels[reason] || reason;
}

function RoutersPage({ routers, backupStatus, reload }) {
  const [message, setMessage] = useState('');

  async function action(router, path, body = {}) {
    setMessage('');
    const data = await api(path, { method: 'POST', body: JSON.stringify(body) });
    setMessage(`Queued ${data.command_type || 'command'}: ${data.id}`);
    reload();
  }

  async function pushConfig(router) {
    const readiness = await api(`/api/devices/${router.id}/apply-readiness`);
    if (!readiness.enabled) {
      setMessage(`Недоступно: ${readiness.reasons.map(reasonText).join(', ')}`);
      return;
    }
    const c = readiness.confirmation;
    const ok = window.confirm(`Это действие изменит профиль доступа на устройстве.\nПеред изменением будет создан backup.\nЕсли проверка не пройдёт, будет выполнен rollback.\nПолная ссылка профиля не будет показана в логах.\nПродолжить?\n\nУстройство: ${c.router}\nКанал: ${c.internet_channel}\nПрофиль: ${c[fields.hiddenProfileUrl]}\nВерсия: ${c.config_version}\nПоле: ${c[legacyField(legacy.deviceService, '_field')]}\nПорт: ${c[fields.linkPort]}`);
    if (!ok) return;
    await action(router, `/api/devices/${router.id}/commands/apply-current-config`, { confirm: true });
  }

  async function createMockDevice() {
    const data = await api('/api/mock/devices', { method: 'POST', body: JSON.stringify({}) });
    setMessage(`Создано тестовое устройство: ${data.name}`);
    reload();
  }

  async function mockAction(router, actionName) {
    await api(`/api/mock/devices/${router.id}/${actionName}`, { method: 'POST', body: JSON.stringify({}) });
    setMessage('Сценарий тестового устройства выполнен');
    reload();
  }

  return (
    <section className="stack">
      {message && <article className="panel"><strong>{message}</strong></article>}
      <article className="panel"><button onClick={createMockDevice}>Создать тестовое устройство</button></article>
      <article className="panel table-panel">
        <h2>Устройства</h2>
        <table><thead><tr><th>Название</th><th>Канал</th><th>Статус</th><th>Служба</th><th>Порт</th><th>Внешний IP</th><th>Адрес профиля</th><th>Проверка</th><th>Задача</th><th>Backup</th><th>Профиль</th><th>Действия</th></tr></thead><tbody>
          {routers.map((router) => {
            const reasons = routerApplyReasons(router, backupStatus);
            const disabled = reasons.length > 0;
            return (
              <tr key={router.id}>
                <td>{router.name || router.hostname}<br /><small>{router.model}</small></td>
                <td>{router.internet_channel_code || <Badge tone="warn">не назначен</Badge>}</td>
                <td><Badge tone={router[fields.serviceStatus] === deviceReadyState ? 'ok' : 'warn'}>{router[fields.serviceStatus]}</Badge></td>
                <td><Badge tone={router[fields.engineStatus] === 'running' ? 'ok' : 'warn'}>{router[fields.engineStatus] || 'unknown'}</Badge></td>
                <td>{router[fields.linkPort] || 'unknown'}</td>
                <td>{router.direct_ip || router.current_external_ip}</td>
                <td>{router[fields.linkAddress] || 'неизвестно'}</td>
                <td>{neutralText(router.last_healthcheck_status || 'нет')}<br /><small>{router.last_healthcheck_at || ''}</small></td>
                <td>{neutralText(router.last_apply_status || 'нет')}<br /><small>версия {router.applied_config_version || 'нет'}</small></td>
                <td><small>{router.last_backup_path || 'нет'}</small></td>
                <td>{router[fields.assignedProfileTitle] || <Badge tone="warn">не назначен</Badge>}<br /><small>{neutralText(router[fields.assignedProfileMask] || '')}</small></td>
                <td>
                  <button className="small" onClick={() => action(router, `/api/devices/${router.id}/commands/run-healthcheck`)}>Проверить связь</button>
                  <button className="small" onClick={() => action(router, `/api/devices/${router.id}/commands/${legacyField(legacy.deviceService, '-audit')}`)}>Диагностика</button>
                  <button className="small" disabled={disabled} title={reasons.map(reasonText).join(', ')} onClick={() => action(router, `/api/devices/${router.id}/commands/rollback-test`)}>Тест rollback</button>
                  <button className="small" disabled={disabled} title={reasons.map(reasonText).join(', ')} onClick={() => pushConfig(router)}>Отправить профиль</button>
                  {router.is_mock && <button className="small" onClick={() => mockAction(router, 'health/success')}>Симулировать норму</button>}
                  {router.is_mock && <button className="small" onClick={() => mockAction(router, 'health/fail')}>Симулировать ошибку связи</button>}
                  {router.is_mock && <button className="small" onClick={() => mockAction(router, 'apply/success')}>Симулировать успешную отправку профиля</button>}
                  {router.is_mock && <button className="small" onClick={() => mockAction(router, 'rollback/success')}>Симулировать rollback</button>}
                  {router.is_mock && <button className="small" onClick={() => mockAction(router, 'incident/link-down')}>Симулировать инцидент</button>}
                  {disabled && <small className="muted">Недоступно: {reasons.map(reasonText).join(', ')}</small>}
                </td>
              </tr>
            );
          })}
        </tbody></table>
      </article>
    </section>
  );
}

function ProvidersPage({ clients, accounts, reload }) {
  const [form, setForm] = useState({ label: '', owner_type: 'my_account', owner_client_id: '', api_base_url: '', api_key: '', renewal_responsible: 'me', payment_flow: 'client_pays_me' });
  const [result, setResult] = useState('');

  async function create(event) {
    event.preventDefault();
    await api('/api/providers/accounts', { method: 'POST', body: JSON.stringify(form) });
    setForm({ ...form, label: '', api_key: '' });
    reload();
  }
  async function action(path) {
    const data = await api(path, { method: 'POST', body: JSON.stringify({}) });
    setResult(neutralText(JSON.stringify(data)));
    reload();
  }

  return (
    <section className="split">
      <form className="panel form" onSubmit={create}>
        <h2>Добавить поставщика</h2>
        <Field label="Название" value={form.label} onChange={(label) => setForm({ ...form, label })} />
        <SelectField label="Тип владельца" value={form.owner_type} onChange={(owner_type) => setForm({ ...form, owner_type })} options={[{ value: 'my_account', label: 'my_account' }, { value: 'client_account', label: 'client_account' }]} />
        <SelectField label="Клиент" value={form.owner_client_id} onChange={(owner_client_id) => setForm({ ...form, owner_client_id })} options={clients} placeholder="Без клиента" />
        <Field label="Адрес API" value={form.api_base_url} onChange={(api_base_url) => setForm({ ...form, api_base_url })} />
        <Field label="Ключ API" value={form.api_key} onChange={(api_key) => setForm({ ...form, api_key })} type="password" />
        <button>Сохранить</button>
        {result && <pre>{result}</pre>}
      </form>
      <article className="panel table-panel">
        <h2>Поставщики</h2>
        <table><thead><tr><th>Название</th><th>Владелец</th><th>Статус</th><th>Последняя синхронизация</th><th>Ключ</th><th>Действия</th></tr></thead><tbody>
          {accounts.map((account) => <tr key={account.id}><td>{account.label}</td><td>{account.owner_type}</td><td><Badge tone={account.api_status === 'ok' ? 'ok' : account.api_status === 'error' ? 'danger' : 'neutral'}>{account.api_status}</Badge></td><td>{account.last_sync_at}</td><td>{account.api_key_masked}</td><td><button className="small" onClick={() => action(`/api/providers/accounts/${account.id}/test`)}>Проверить</button><button className="small" onClick={() => action(`/api/providers/accounts/${account.id}/sync`)}>Синхронизировать</button></td></tr>)}
        </tbody></table>
      </article>
    </section>
  );
}

function AccessProfilesPage({ profiles, channels, reload }) {
  const [manual, setManual] = useState({ title: '', protocol: 'profile', connection_url: '' });
  async function createManual(event) {
    event.preventDefault();
    await api('/api/access-profiles/manual', { method: 'POST', body: JSON.stringify(manual) });
    setManual({ title: '', protocol: 'profile', connection_url: '' });
    reload();
  }
  return (
    <section className="stack">
      <form className="panel form horizontal" onSubmit={createManual}>
        <h2>Ручной профиль доступа</h2>
        <Field label="Название" value={manual.title} onChange={(title) => setManual({ ...manual, title })} />
        <Field label="Тип" value={manual.protocol} onChange={(protocol) => setManual({ ...manual, protocol })} />
        <Field label="Ссылка профиля" value={manual.connection_url} onChange={(connection_url) => setManual({ ...manual, connection_url })} type="password" />
        <button>Создать зашифрованный профиль</button>
      </form>
      <article className="panel table-panel">
        <h2>Профили доступа</h2>
        <table><thead><tr><th>Название</th><th>Источник</th><th>ID</th><th>Версия</th><th>Тип</th><th>Локация</th><th>Сервер</th><th>Срок</th><th>Канал</th><th>Статус</th><th>Ссылка</th><th>Внешнее изменение</th><th>Действия</th></tr></thead><tbody>
          {profiles.map((config) => <tr key={config.id}><td>{config.title}</td><td>{config.source_type}</td><td>{config[fields.providerProfileId]}</td><td>{config.config_version}</td><td>{config.protocol}</td><td>{config.location_id}</td><td>{config.server_id}</td><td>{config.expires_at}</td><td>{config.assigned_channel_code}</td><td><Badge>{config.status}</Badge></td><td>{config.connection_url_masked}</td><td>{config.synced_external_change ? <Badge tone="warn">обновлён после отключения старой автоматизации</Badge> : <Badge>нет</Badge>}</td><td><select defaultValue="" onChange={(event) => event.target.value && api(`/api/access-profiles/${config.id}/assign-channel`, { method: 'POST', body: JSON.stringify({ internet_channel_id: event.target.value }) }).then(reload)}><option value="">Назначить</option>{channels.map((channel) => <option key={channel.id} value={channel.id}>{channel.code}</option>)}</select></td></tr>)}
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
    const data = await api('/api/setup-links', { method: 'POST', body: JSON.stringify(form) });
    setCommand(data.command);
    reload();
  }
  return (
    <section className="split">
      <form className="panel form" onSubmit={create}>
        <h2>Создать ссылку подключения</h2>
        <SelectField label="Клиент" value={form.client_id} onChange={(client_id) => setForm({ ...form, client_id })} options={clients} />
        <SelectField label="Объект" value={form.site_id} onChange={(site_id) => setForm({ ...form, site_id })} options={sites.filter((site) => !form.client_id || site.client_id === form.client_id)} />
        <SelectField label="Канал" value={form.internet_channel_id} onChange={(internet_channel_id) => setForm({ ...form, internet_channel_id })} options={channels.filter((channel) => !form.site_id || channel.site_id === form.site_id)} />
        <Field label="Срок действия, часов" value={form.expires_in_hours} onChange={(expires_in_hours) => setForm({ ...form, expires_in_hours })} type="number" />
        <button>Создать</button>
        {command && <code className="command">{command}</code>}
      </form>
      <TablePanel title="Ссылки подключения" headers={['Клиент', 'Объект', 'Канал', 'Статус', 'Истекает', 'Использована']} rows={tokens.map((token) => [token.client_name, token.site_name, token.internet_channel_code, <Badge key={token.id}>{token.status}</Badge>, token.expires_at, token.used_at])} />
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
      <div className="status-row"><span>daily timer enabled</span><Badge tone={backupStatus?.daily_timer_enabled ? 'ok' : 'warn'}>{backupStatus?.daily_timer_enabled ? 'yes' : 'no'}</Badge></div>
      <div className="status-row"><span>next run</span><strong>{backupStatus?.daily_timer_next_run || 'unknown'}</strong></div>
      <div className="status-row"><span>last run</span><strong>{backupStatus?.daily_timer_last_run || 'unknown'}</strong></div>
      <div className="status-row"><span>timer status</span><strong>{backupStatus?.daily_timer_status || 'unknown'}</strong></div>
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

function TasksPage({ tasks }) {
  return <TablePanel title="Задачи" headers={['Тип', 'Статус', 'Результат', 'Создана', 'Завершена']} rows={tasks.map((task) => [task.command_type, <Badge key={task.id}>{task.status}</Badge>, task.result_status || '', task.created_at, task.finished_at])} />;
}

function IncidentsPage({ incidents }) {
  return <TablePanel title="Инциденты" headers={['Название', 'Статус', 'Важность', 'Устройство', 'Канал', 'Создан']} rows={incidents.map((incident) => [incident.title, <Badge key={incident.id} tone={incident.status === 'open' ? 'warn' : 'ok'}>{incident.status}</Badge>, incident.severity, incident.router_name, incident.internet_channel_code, incident.created_at])} />;
}

function SettingsPage({ status, user, reload }) {
  const [passwordForm, setPasswordForm] = useState({ current_password: '', new_password: '', repeat_password: '' });
  const [emailForm, setEmailForm] = useState({ current_password: '', new_email: '' });
  const [message, setMessage] = useState('');

  async function changePassword(event) {
    event.preventDefault();
    const data = await api('/api/account/change-password', { method: 'POST', body: JSON.stringify(passwordForm) });
    setMessage(`Пароль изменён: ${data.session_policy}`);
    setPasswordForm({ current_password: '', new_password: '', repeat_password: '' });
  }

  async function requestEmailChange(event) {
    event.preventDefault();
    const data = await api('/api/account/change-email/request', { method: 'POST', body: JSON.stringify(emailForm) });
    setMessage(data.message || `Статус смены email: ${data.status}`);
    setEmailForm({ current_password: '', new_email: '' });
    reload();
  }

  return (
    <section className="stack">
      {message && <article className="panel"><strong>{message}</strong></article>}
      <article className="panel readable">
        <h2>Настройки безопасности</h2>
        <div className="status-row"><span>Текущий администратор</span><strong>{user.email}</strong></div>
        <div className="status-row"><span>SMTP настроен</span><Badge tone={status?.smtp?.configured ? 'ok' : 'warn'}>{status?.smtp?.configured ? 'да' : 'нет'}</Badge></div>
        <div className="status-row"><span>Восстановление пароля по email</span><Badge tone={status?.smtp?.password_reset_email_available ? 'ok' : 'warn'}>{status?.smtp?.password_reset_email_available ? 'доступно' : 'недоступно'}</Badge></div>
        <div className="status-row"><span>Подтверждение смены email</span><Badge tone={status?.smtp?.email_change_confirmation_available ? 'ok' : 'warn'}>{status?.smtp?.email_change_confirmation_available ? 'доступно' : 'недоступно'}</Badge></div>
      </article>
      <form className="panel form readable" onSubmit={changePassword}>
        <h2>Сменить пароль</h2>
        <Field label="Текущий пароль" type="password" value={passwordForm.current_password} onChange={(current_password) => setPasswordForm({ ...passwordForm, current_password })} />
        <Field label="Новый пароль" type="password" value={passwordForm.new_password} onChange={(new_password) => setPasswordForm({ ...passwordForm, new_password })} />
        <Field label="Повторите новый пароль" type="password" value={passwordForm.repeat_password} onChange={(repeat_password) => setPasswordForm({ ...passwordForm, repeat_password })} />
        <p className="muted">Минимум 12 символов и минимум 3 класса: строчные, заглавные, цифры, символы.</p>
        <button>Сменить пароль</button>
      </form>
      <form className="panel form readable" onSubmit={requestEmailChange}>
        <h2>Сменить email</h2>
        <Field label="Текущий пароль" type="password" value={emailForm.current_password} onChange={(current_password) => setEmailForm({ ...emailForm, current_password })} />
        <Field label="Новый email" type="email" value={emailForm.new_email} onChange={(new_email) => setEmailForm({ ...emailForm, new_email })} />
        <button>Запросить смену email</button>
        {!status?.smtp?.configured && <p className="muted">Подтверждение по email пока не настроено. Используйте серверную CLI-команду.</p>}
      </form>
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
        <table><thead><tr>{headers.map((header) => <th key={header}>{header}</th>)}</tr></thead><tbody>{rows.map((row, index) => <tr key={index}>{row.map((cell, cellIndex) => <td key={cellIndex}>{neutralText(cell)}</td>)}</tr>)}</tbody></table>
    </article>
  );
}

function App() {
  const [user, setUser] = useState(null);
  const [page, setPage] = useState('dashboard');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [data, setData] = useState({ clients: [], sites: [], channels: [], routers: [], accounts: [], profiles: [], tokens: [], logs: [], tasks: [], incidents: [], status: null, backupStatus: null });

  async function loadAll() {
    setError('');
    const status = await api('/api/system/status');
    const [clients, sites, channels, routers, accounts, profiles, tokens, backupStatus, logs, tasks, incidents] = await Promise.all([
      api('/api/clients'),
      api('/api/sites'),
      api('/api/channels'),
      api('/api/devices'),
      api('/api/providers/accounts'),
      api('/api/access-profiles'),
      api('/api/setup-links'),
      api('/api/backups/status'),
      api('/api/audit-logs'),
      api('/api/tasks'),
      api('/api/incidents'),
    ]);
    setData({ clients, sites, channels, routers, accounts, profiles, tokens, backupStatus, logs, tasks, incidents, status });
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
  if (window.location.pathname === '/reset-password') return <ResetPasswordPage />;
  if (!user) return <Login onLogin={(loggedUser) => { setUser(loggedUser); loadAll().catch((err) => setError(err.message)); }} />;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span>EdgeLink</span><strong>Manager</strong></div>
        <nav>{navItems.map(([key, label]) => <button key={key} className={page === key ? 'active' : ''} onClick={() => switchPage(key)}>{label}</button>)}</nav>
      </aside>
      <main className="content">
        <header className="topbar">
          <div><p className="eyebrow">EdgeLink Manager</p><h1>{navItems.find(([key]) => key === page)?.[1]}</h1></div>
          <div className="userbox"><span>{user.email}</span><button className="small" onClick={() => loadAll().catch((err) => setError(err.message))}>Обновить</button><button className="small" onClick={logout}>Выйти</button></div>
        </header>
        {error && <p className="error">{error}</p>}
        {page === 'dashboard' && <Dashboard backupStatus={data.backupStatus} channels={data.channels} routers={data.routers} profiles={data.profiles} incidents={data.incidents} />}
        {page === 'clients' && <ClientsPage clients={data.clients} reload={loadAll} />}
        {page === 'sites' && <SitesPage clients={data.clients} sites={data.sites} reload={loadAll} />}
        {page === 'channels' && <ChannelsPage clients={data.clients} sites={data.sites} channels={data.channels} routers={data.routers} profiles={data.profiles} reload={loadAll} />}
        {page === 'routers' && <RoutersPage routers={data.routers} backupStatus={data.backupStatus} reload={loadAll} />}
        {page === 'providers' && <ProvidersPage clients={data.clients} accounts={data.accounts} reload={loadAll} />}
        {page === 'profiles' && <AccessProfilesPage profiles={data.profiles} channels={data.channels} reload={loadAll} />}
        {page === 'tasks' && <TasksPage tasks={data.tasks} />}
        {page === 'incidents' && <IncidentsPage incidents={data.incidents} />}
        {page === 'enrollment' && <EnrollmentPage clients={data.clients} sites={data.sites} channels={data.channels} tokens={data.tokens} reload={loadAll} />}
        {page === 'backups' && <BackupsPage backupStatus={data.backupStatus} />}
        {page === 'logs' && <LogsPage logs={data.logs} />}
        {page === 'settings' && <SettingsPage status={data.status} user={user} reload={loadAll} />}
      </main>
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);
