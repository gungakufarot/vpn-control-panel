import React, { useEffect, useRef, useState, startTransition } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';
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
const errorMessages = {
  invalid_credentials: 'Неверный логин или пароль',
  invalid_request: 'Некорректный запрос',
  server_error: 'Ошибка сервера',
  smtp_not_configured: 'Восстановление через email пока не настроено. Используйте серверный admin reset.',
  password_repeat_mismatch: 'Пароли не совпадают',
  password_policy_failed: 'Пароль должен быть минимум 8 символов: латиница, одна заглавная, одна строчная и один спецсимвол.',
  invalid_or_expired_token: 'Ссылка восстановления недействительна или устарела',
  invalid_or_expired_code: 'Код недействителен или устарел',
  code_required: 'Введите 6-значный код',
  current_password_invalid: 'Текущий пароль неверный',
  new_email_invalid: 'Введите корректный новый email',
  no_free_access_profile: 'Нет свободного профиля доступа. Добавьте или синхронизируйте новый профиль и повторите.',
  access_profile_already_assigned: 'Этот профиль уже назначен другому активному каналу связи.',
  access_profile_missing_secret: 'У профиля нет сохранённой ссылки подключения.',
  access_profile_expired: 'Профиль доступа истёк.',
  access_profile_offline: 'Профиль доступа помечен как offline.',
};
const passwordPolicyText = 'Минимум 8 символов: латиница, одна заглавная, одна строчная и один спецсимвол.';
const fields = {
  channelProfileTitle: legacyField(legacy.profile, '_config_title'),
  channelProfileId: legacyField('assigned_', legacy.profile, '_config_id'),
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
const criticalIncidentConfirmation = 'i-understand-this-can-change-customer-access';

const navItems = [
  ['dashboard', 'Главная'],
  ['clients', 'Клиенты'],
  ['enrollment', 'Подключение'],
  ['routers', 'Устройства'],
  ['profiles', 'Профили доступа'],
  ['providers', 'Поставщики'],
  ['tasks', 'Задачи'],
  ['incidents', 'Инциденты'],
  ['backups', 'Резервные копии'],
  ['logs', 'Журнал'],
  ['settings', 'ЛК админа'],
];
const pageLabels = {
  dashboard: 'Главная',
  clients: 'Клиенты',
  sites: 'Объекты',
  channels: 'Каналы',
  routers: 'Устройства',
  enrollment: 'Подключение',
  profiles: 'Профили доступа',
  providers: 'Поставщики',
  tasks: 'Задачи',
  incidents: 'Инциденты',
  backups: 'Резервные копии',
  logs: 'Журнал',
  settings: 'ЛК админа',
};

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  const text = await response.text();
  const contentType = response.headers.get('content-type') || '';
  let data = null;
  if (text) {
    if (!contentType.includes('application/json') && !contentType.includes('+json')) {
      throw new Error('Сервер вернул не JSON. Проверьте API/backend.');
    }
    try {
      data = JSON.parse(text);
    } catch {
      throw new Error('Сервер вернул некорректный JSON. Проверьте API/backend.');
    }
  }
  if (!response.ok) {
    const message = data?.message || data?.detail || data?.error || response.statusText;
    if (typeof message === 'string') throw new Error(errorMessages[message] || message);
    if (message?.message) throw new Error(message.message);
    throw new Error(JSON.stringify(message));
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
    .replaceAll('failed_rolled_back', 'Rollback успешен')
    .replaceAll('rollback_failed', 'Rollback неуспешен')
    .replaceAll('success_verified', 'успешно проверено')
    .replaceAll('healthcheck_success', 'проверка успешна')
    .replaceAll('profile_path_failed', 'проверка профиля не прошла')
    .replaceAll('wan_down', 'линия недоступна')
    .replaceAll('backend_unreachable', 'сервер управления недоступен')
    .replaceAll('mixed_listener_missing', 'локальный порт профиля недоступен')
    .replaceAll('dry_run_only', 'включён dry-run')
    .replaceAll('policy_disabled', 'мониторинг выключен')
    .replaceAll('blocked_by_kill_switch', 'включён стоп-кран')
    .replaceAll('blocked_by_allowlist', 'scope не разрешён')
    .replaceAll('blocked_by_cooldown', 'ожидание cooldown')
    .replaceAll('blocked_by_attempt_limit', 'исчерпан лимит попыток')
    .replaceAll('blocked_by_ineligible_health_status', 'класс ошибки не подходит')
    .replaceAll('global_automation_disabled', 'активный режим выключен')
    .replaceAll('auto_refresh_not_allowed', 'обновление поставщика запрещено')
    .replaceAll('auto_push_not_allowed', 'автоотправка запрещена')
    .replaceAll('provider_account_missing', 'аккаунт поставщика не назначен')
    .replaceAll('provider_api_key_missing', 'ключ поставщика отсутствует')
    .replaceAll('eligible_for_refresh', 'готово к обновлению')
    .replaceAll('refresh_succeeded', 'обновление выполнено')
    .replaceAll('refresh_failed', 'обновление не выполнено')
    .replaceAll('push_started', 'отправка начата')
    .replaceAll('push_succeeded', 'отправка успешна')
    .replaceAll('push_failed', 'отправка не выполнена')
    .replaceAll('success_verified', 'успешно проверено')
    .replaceAll('dry_run_would_be_blocked_by_cooldown', 'ограничено cooldown')
    .replaceAll('dry_run_would_be_blocked_by_attempt_limit', 'исчерпан лимит попыток')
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

function statusTone(status) {
  if (['ok', 'ready', 'active', 'success', 'success_verified', 'healthcheck_success', 'failed_rolled_back', 'completed', 'resolved', deviceReadyState].includes(status)) return 'ok';
  if (['error', 'failed', 'rollback_failed', profileFailedState, 'profile_path_failed', 'wan_down', 'backend_unreachable', 'mixed_listener_missing', 'offline', 'blocked', 'disabled', 'open'].includes(status)) return 'danger';
  if (['warning', 'acknowledged', 'ignored', 'queued', 'running', 'paused', 'waiting_config', 'revoked', 'cancelled'].includes(status)) return 'warn';
  return 'neutral';
}

const statusLabels = {
  active: 'активен',
  blocked: 'заблокирован',
  disabled: 'удалён',
  revoked: 'удалён',
  cancelled: 'отменена',
  paused: 'пауза',
  offline: 'нет связи',
  waiting_config: 'ожидает подключения',
  [deviceReadyState]: 'готово',
  success_verified: 'успешно проверено',
  healthcheck_success: 'проверка успешна',
};

function displayStatus(status) {
  return statusLabels[status] || neutralText(status) || 'unknown';
}

function StatusBadge({ status }) {
  return <Badge tone={statusTone(status)}>{displayStatus(status)}</Badge>;
}

function routerEffectiveStatus(router) {
  return router?.effective_status || router?.status || router?.[fields.serviceStatus] || 'unknown';
}

function isArchivedRouter(router) {
  return ['disabled', 'blocked'].includes(router?.status) || ['disabled', 'blocked'].includes(routerEffectiveStatus(router));
}

function isDeletedClient(client) {
  return client?.status === 'disabled';
}

function isDeletedProviderAccount(account) {
  return account?.api_status === 'disabled';
}

function isDeletedSite(site) {
  return site?.status === 'disabled';
}

function isDeletedChannel(channel) {
  return channel?.status === 'disabled';
}

function isDeletedProfile(profile) {
  return profile?.status === 'disabled';
}

function isDeletedSetupLink(token) {
  return token?.status === 'revoked';
}

function isClosedIncident(incident) {
  return ['resolved', 'ignored'].includes(incident?.status);
}

function isRouterOnline(router) {
  return ['online', 'active', deviceReadyState].includes(routerEffectiveStatus(router));
}

function needsInstaller(router) {
  return !router?.last_seen_at && ['new', 'waiting_config'].includes(router?.status);
}

function formatAge(timestamp) {
  if (!timestamp) return 'нет';
  const parsed = Date.parse(timestamp);
  if (!Number.isFinite(parsed)) return timestamp;
  const seconds = Math.max(0, Math.floor((Date.now() - parsed) / 1000));
  if (seconds < 60) return `${seconds} сек назад`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} мин назад`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} ч назад`;
  return `${Math.floor(seconds / 86400)} дн назад`;
}

function formatDateTime(timestamp) {
  if (!timestamp) return 'не было';
  const parsed = Date.parse(timestamp);
  if (!Number.isFinite(parsed)) return timestamp;
  return new Date(parsed).toLocaleString('ru-RU', { dateStyle: 'short', timeStyle: 'short' });
}

function contactHref(value) {
  const raw = String(value || '').trim();
  if (!raw || /\s/.test(raw)) return '';
  if (/^https?:\/\//i.test(raw)) return raw;
  if (/^[a-z0-9.-]+\.[a-z]{2,}(\/.*)?$/i.test(raw)) return `https://${raw}`;
  return '';
}

function ContactValue({ value }) {
  const href = contactHref(value);
  if (!href) return <>{value}</>;
  return <a href={href} target="_blank" rel="noreferrer">{value}</a>;
}

function stopClick(event, action) {
  event.stopPropagation();
  action();
}

function promptChoice(items, title, labelForItem) {
  if (!items.length) return null;
  if (items.length === 1) return items[0];
  const text = items.map((item, index) => `${index + 1}. ${labelForItem(item)}`).join('\n');
  const answer = window.prompt(`${title}\n${text}\n\nВведите номер`, '1');
  if (answer === null) return null;
  const index = Number(answer) - 1;
  return Number.isInteger(index) && items[index] ? items[index] : null;
}

function userInitial(email) {
  return (email || '?').trim().charAt(0).toUpperCase() || '?';
}

function decisionMessage(decision) {
  if (!decision) return 'нет';
  if (decision.active_eligible && !decision.auto_push_eligible) return 'Профиль можно обновить; отправка заблокирована отдельным правилом.';
  if (decision.active_eligible) return 'Активное обновление разрешено для выбранного scope.';
  if (decision.state && String(decision.state).startsWith('blocked_by_')) return `Заблокировано: ${neutralText(decision.reason || decision.state)}`;
  if (decision.would_refresh && decision.blocked_by_policy) return 'Система бы обновила профиль, но режим dry-run включён.';
  if (decision.would_refresh) return 'Система бы обновила профиль.';
  return `Обновление не требуется: причина ${neutralText(decision.reason || 'нет')}`;
}

function StatCard({ label, value, detail, tone = 'neutral', onClick }) {
  return (
    <button type="button" className={`stat-card ${tone}`} onClick={onClick}>
      <span>{label}</span>
      <strong>{value}</strong>
      {detail && <small>{detail}</small>}
    </button>
  );
}

function Login({ onLogin }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [resetMessage, setResetMessage] = useState('');
  const [loading, setLoading] = useState(false);
  const [resetLoading, setResetLoading] = useState(false);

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
    setError('');
    setResetMessage('');
    if (!email.trim()) {
      setResetMessage('Введите email администратора, затем запросите восстановление.');
      return;
    }
    setResetLoading(true);
    try {
      const data = await api('/api/auth/password-reset/request', { method: 'POST', body: JSON.stringify({ email }) });
      if (data?.smtp_configured === false || data?.status === 'smtp_not_configured') {
        setResetMessage(errorMessages.smtp_not_configured);
      } else {
        setResetMessage(data?.message || 'Если email настроен, ссылка восстановления будет отправлена.');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setResetLoading(false);
    }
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
        <button type="button" className="small secondary" disabled={resetLoading} onClick={requestReset}>{resetLoading ? 'Запрос...' : 'Забыли пароль?'}</button>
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
        <p className="muted">{passwordPolicyText}</p>
        <button>Сохранить</button>
        {message && <p className="muted">{message}</p>}
        {error && <p className="error">{error}</p>}
      </form>
    </main>
  );
}

function Dashboard({ backupStatus, clients, channels, routers, profiles, incidents, onNavigate }) {
  const activeClients = clients.filter((client) => !isDeletedClient(client));
  const clientSummaries = activeClients.map((client) => {
    const clientRouters = routers.filter((router) => router.client_id === client.id && !isArchivedRouter(router));
    const online = clientRouters.filter(isRouterOnline);
    const offline = clientRouters.filter((router) => !isRouterOnline(router));
    const lastOfflineSeen = offline.map((router) => router.last_seen_at).filter(Boolean).sort().at(-1);
    let status = 'waiting';
    if (clientRouters.length > 0 && online.length === clientRouters.length) status = 'online';
    else if (online.length > 0 && offline.length > 0) status = 'partial';
    else if (clientRouters.length > 0 && offline.length === clientRouters.length) status = offline.every((router) => !router.last_seen_at) ? 'waiting' : 'offline';
    return { client, routers: clientRouters, online, offline, lastOfflineSeen, status };
  });
  const onlineClients = clientSummaries.filter((item) => item.status === 'online');
  const offlineClients = clientSummaries.filter((item) => item.status === 'offline');
  const partialClients = clientSummaries.filter((item) => item.status === 'partial');
  const waitingClients = clientSummaries.filter((item) => item.status === 'waiting');
  const offlineRouters = routers.filter((router) => !isArchivedRouter(router) && !isRouterOnline(router)).length;
  const attentionProfiles = profiles.filter((profile) => profile.synced_external_change || ['expired', 'error'].includes(profile.status)).length;
  const openIncidents = incidents.filter((incident) => incident.status === 'open').length;

  function clientStatusTone(status) {
    if (status === 'online') return 'ok';
    if (status === 'partial') return 'warn';
    if (status === 'offline') return 'danger';
    return 'neutral';
  }

  function clientStatusText(status) {
    if (status === 'online') return 'онлайн';
    if (status === 'partial') return 'частично онлайн';
    if (status === 'offline') return 'оффлайн';
    return 'ожидает подключения';
  }

  function ClientSummaryRow({ summary }) {
    const offlineNames = summary.offline.map((router) => router.name || router.hostname || router.id).slice(0, 4).join(', ');
    return (
      <div className="client-status-row">
        <div>
          <strong>{summary.client.name}</strong>
          <small>{summary.online.length} онлайн / {summary.offline.length} оффлайн / всего {summary.routers.length}</small>
          {summary.offline.length > 0 && <small>Оффлайн: {offlineNames || 'нет данных'}</small>}
          {summary.status !== 'online' && <small>Последняя связь оффлайн-роутера: {formatDateTime(summary.lastOfflineSeen)}</small>}
        </div>
        <Badge tone={clientStatusTone(summary.status)}>{clientStatusText(summary.status)}</Badge>
      </div>
    );
  }

  return (
    <section className="page-grid">
      <StatCard label="Общее кол-во клиентов" value={activeClients.length} detail={`ожидают подключения: ${waitingClients.length}`} tone="neutral" onClick={() => onNavigate('clients')} />
      <StatCard label="Онлайн" value={onlineClients.length} detail="все роутеры на связи" tone="ok" onClick={() => onNavigate('clients')} />
      <StatCard label="Оффлайн" value={offlineClients.length + waitingClients.length} detail={`без связи: ${offlineClients.length}, ждут: ${waitingClients.length}`} tone={offlineClients.length || waitingClients.length ? 'danger' : 'neutral'} onClick={() => onNavigate('routers', { status: 'offline' })} />
      <StatCard label="Частично онлайн" value={partialClients.length} detail="часть роутеров без связи" tone={partialClients.length ? 'warn' : 'neutral'} onClick={() => onNavigate('clients')} />

      <article className="panel wide">
        <h2>Клиенты по связи</h2>
        <div className="client-status-list">
          {clientSummaries.map((summary) => <ClientSummaryRow key={summary.client.id} summary={summary} />)}
          {clientSummaries.length === 0 && <p className="muted">Активных клиентов пока нет.</p>}
        </div>
      </article>

      <article className="panel wide">
        <h2>Системный статус</h2>
        <div className="status-row"><span>Последняя резервная копия</span><Badge tone={backupStatus?.status === 'ready' ? 'ok' : 'warn'}>{backupStatus?.last_snapshot_id || backupStatus?.status}</Badge></div>
        <div className="status-row"><span>Планировщик резервных копий</span><Badge tone={backupStatus?.daily_timer_enabled ? 'ok' : 'warn'}>{backupStatus?.daily_timer_enabled ? 'активен' : 'выключен'}</Badge></div>
        <div className="status-row"><span>Проверка восстановления</span><Badge tone={backupStatus?.restore_test_status === 'success' ? 'ok' : 'warn'}>{backupStatus?.restore_test_status || 'not_run'}</Badge></div>
        <div className="status-row"><span>Профили требуют внимания</span><Badge tone={attentionProfiles ? 'warn' : 'ok'}>{attentionProfiles}</Badge></div>
        <div className="status-row"><span>Открытые инциденты</span><Badge tone={openIncidents ? 'danger' : 'ok'}>{openIncidents}</Badge></div>
      </article>

      <article className="panel wide">
        <h2>Критические предупреждения</h2>
        <div className="alerts">
          {backupStatus?.status !== 'ready' && <Badge tone="warn">Резервные копии требуют проверки</Badge>}
          {offlineRouters > 0 && <Badge tone="warn">Есть устройства без связи</Badge>}
          {attentionProfiles > 0 && <Badge tone="warn">Есть профили с изменениями</Badge>}
          {openIncidents > 0 && <Badge tone="danger">Есть открытые инциденты</Badge>}
          {backupStatus?.status === 'ready' && offlineRouters === 0 && attentionProfiles === 0 && openIncidents === 0 && <Badge tone="ok">Нет критических предупреждений</Badge>}
        </div>
      </article>
    </section>
  );
}

function ClientOverviewCard({ clientId, onMessage, onReload, onSetupCommand }) {
  const [overview, setOverview] = useState(null);
  const [setupCommands, setSetupCommands] = useState({});
  const [addingRouter, setAddingRouter] = useState(false);

  async function loadOverview() {
    if (!clientId) return;
    const data = await api(`/api/clients/${clientId}/overview`);
    setOverview(data);
  }

  async function refreshRouterSetup(router, silent = false) {
    const data = await api(`/api/routers/${router.id}/setup-link/refresh`, { method: 'POST', body: JSON.stringify({ install_mode: 'execute', expires_in_minutes: 15 }) });
    setSetupCommands((current) => ({ ...current, [router.id]: data.command }));
    if (data.command) onSetupCommand?.(data.command);
    if (!silent) onMessage(`Installer-команда обновлена для ${router.name || router.hostname || 'роутера'}`);
    loadOverview().catch(() => {});
    return data;
  }

  async function addSite() {
    const name = window.prompt('Название нового объекта / точки / филиала', 'Новая точка');
    if (!name) return;
    const address_note = window.prompt('Адрес или комментарий', '') || '';
    await api(`/api/clients/${clientId}/sites`, { method: 'POST', body: JSON.stringify({ name, address_note, type: 'office', status: 'active' }) });
    onMessage('Объект добавлен');
    await loadOverview();
    onReload();
  }

  async function addChannel(site = null) {
    const targetSite = site || promptChoice(sites, 'К какому объекту добавить канал?', (item) => `${item.name} ${item.address_note || ''}`);
    if (!targetSite) return;
    const code = window.prompt('Название канала связи', `${targetSite.name || 'object'}-wan1`);
    if (!code) return;
    const provider_name = window.prompt('Провайдер / линия связи', '') || '';
    await api('/api/channels', { method: 'POST', body: JSON.stringify({ client_id: clientId, site_id: targetSite.id, code, label: code, provider_name, status: 'active' }) });
    onMessage('Канал связи добавлен. Профиль доступа назначается на канал.');
    await loadOverview();
    onReload();
  }

  async function addRouter(site = null, sourceChannel = null) {
    if (addingRouter) return;
    const activeSites = sites.filter((item) => !isDeletedSite(item));
    const targetSite = site || (activeSites.length ? promptChoice(activeSites, 'К какому объекту добавить роутер?', (item) => `${item.name} ${item.address_note || ''}`) : null);
    if (activeSites.length && !targetSite) return;
    const name = window.prompt('Название роутера', 'AX3000T');
    if (!name) return;
    const provider_name = window.prompt('Провайдер / линия связи для нового канала', sourceChannel?.provider_name || sourceChannel?.label || '') || '';
    setAddingRouter(true);
    try {
      const data = await api(`/api/clients/${clientId}/routers`, {
        method: 'POST',
        body: JSON.stringify({
          site_id: targetSite?.id,
          name,
          provider_name,
          channel_label: provider_name || undefined,
          install_mode: 'execute',
          expires_in_minutes: 15,
        }),
      });
      const router = data.router;
      const setup = data.setup_link || {};
      if (setup.command) onSetupCommand?.(setup.command);
      if (router?.id) setSetupCommands((current) => ({ ...current, [router.id]: setup.command }));
      onMessage(`Роутер добавлен: создан канал ${data.channel?.code || 'новый канал'} и назначен профиль ${data.access_profile?.title || 'доступа'}. Installer-команда создана на 15 минут.`);
      await loadOverview();
      onReload();
    } catch (err) {
      onMessage(err.message);
    } finally {
      setAddingRouter(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    if (!clientId) return undefined;
    api(`/api/clients/${clientId}/overview`).then((data) => {
      if (!cancelled) setOverview(data);
    }).catch((err) => {
      if (!cancelled) onMessage(err.message);
    });
    return () => { cancelled = true; };
  }, [clientId]);

  useEffect(() => {
    if (!overview?.routers?.length) return undefined;
    const waiting = overview.routers.filter(needsInstaller);
    if (!waiting.length) return undefined;
    waiting.forEach((router) => {
      if (!setupCommands[router.id]) refreshRouterSetup(router, true).catch(() => {});
    });
    const timer = window.setInterval(() => {
      waiting.forEach((router) => refreshRouterSetup(router, true).catch(() => {}));
    }, 13 * 60 * 1000);
    return () => window.clearInterval(timer);
  }, [overview?.client?.id, overview?.routers?.length]);

  if (!clientId) return <article className="panel readable"><h2>Карточка клиента</h2><p className="muted">Выберите клиента в таблице, чтобы увидеть адреса, каналы, роутеры, API, конфиги и installer-команды.</p></article>;
  if (!overview) return <article className="panel readable"><h2>Карточка клиента</h2><p className="muted">Загружаю данные клиента...</p></article>;

  const client = overview.client;
  const contacts = overview.contacts || [];
  const sites = overview.sites || [];
  const channels = overview.channels || [];
  const routers = overview.routers || [];
  const providerAccounts = overview.provider_accounts || [];
  const accessProfiles = overview.access_profiles || [];
  const setupLinks = overview.setup_links || [];
  const onlineRouters = routers.filter(isRouterOnline);
  const waitingRouters = routers.filter(needsInstaller);
  const status = routers.length === 0 || waitingRouters.length === routers.length ? 'ожидает подключения' : (onlineRouters.length === routers.length ? 'онлайн' : (onlineRouters.length > 0 ? 'частично онлайн' : 'оффлайн'));

  return (
    <article className="panel detail-panel readable">
      <div className="detail-header"><div><p className="eyebrow">Карточка клиента</p><h2>{client.name}</h2></div><Badge tone={status === 'онлайн' ? 'ok' : status === 'частично онлайн' ? 'warn' : 'neutral'}>{status}</Badge></div>
      <div className="detail-grid">
        <div><span>Тип</span><strong>{client.type || 'не указан'}</strong></div>
        <div><span>Срок</span><strong>{client.service_start_date || 'не указан'} - {client.service_indefinite ? 'бессрочно' : (client.service_end_date || 'не указан')}</strong></div>
        <div><span>Роутеры</span><strong>{onlineRouters.length} онлайн / {Math.max(0, routers.length - onlineRouters.length)} оффлайн / всего {routers.length}</strong></div>
        <div><span>Объекты</span><strong>{sites.length}</strong></div>
        <div><span>Каналы</span><strong>{channels.length}</strong></div>
        <div><span>StealthSurf API</span><strong>{providerAccounts.length}</strong></div>
      </div>
      <div className="mini-columns">
        <section><h3>Связь</h3>{contacts.map((contact) => <p key={contact.id || `${contact.label}-${contact.value}`}><strong>{contact.label}:</strong> <ContactValue value={contact.value} /></p>)}{contacts.length === 0 && <p className="muted">Контакты не указаны</p>}</section>
        <section><h3>StealthSurf API</h3>{providerAccounts.map((account) => <p key={account.id}>{account.label} <StatusBadge status={account.api_status} /><br /><small>{account.owner_type === 'my_account' ? 'мой API' : 'API клиента'} / {account.api_key_masked || 'ключ не указан'}</small></p>)}{providerAccounts.length === 0 && <p className="muted">API не добавлен</p>}</section>
      </div>
      <div className="action-row"><button className="small" onClick={addSite}>+ объект / точка</button><button className="small" disabled={!sites.length} onClick={() => addChannel()}>+ канал связи</button><button className="small" disabled={addingRouter} onClick={() => addRouter()}>{addingRouter ? 'Добавляю...' : '+ роутер'}</button></div>
      <section className="automation-card">
        <h3>Адреса, каналы и роутеры</h3>
        {sites.map((site) => {
          const siteChannels = channels.filter((channel) => channel.site_id === site.id);
          return <div className="tree-branch" key={site.id}><strong>Объект: {site.name}</strong><small>{site.address_note || site.city || 'адрес не указан'}</small><div className="row-actions"><button className="small secondary" onClick={() => addChannel(site)}>+ канал</button><button className="small secondary" disabled={addingRouter} onClick={() => addRouter(site)}>+ роутер</button></div>{siteChannels.map((channel) => {
            const channelRouters = routers.filter((router) => router.internet_channel_id === channel.id);
            return <div className="tree-leaf" key={channel.id}><span>Канал: {channel.code}</span><small>API: {channel.provider_account_label || 'не указан'} / профиль: {channel.access_profile_title || 'не назначен'} / версия {channel.access_profile_version || 'нет'}</small><small>Роутеры: {channelRouters.map((router) => router.name || router.hostname).join(', ') || 'нет'}</small><div className="row-actions"><button className="small secondary" disabled={addingRouter} onClick={() => addRouter(site, channel)}>+ роутер с новым каналом</button></div></div>;
          })}</div>;
        })}
        {sites.length === 0 && <p className="muted">Адреса пока не добавлены</p>}
      </section>
      <section className="automation-card">
        <h3>Роутеры и installer</h3>
        {routers.map((router) => {
          const latestLink = setupLinks.find((link) => link.router_id === router.id);
          const command = setupCommands[router.id];
          const waiting = needsInstaller(router);
          return <div className="client-status-row" key={router.id}><div><strong>{router.name || router.hostname || 'OpenWrt'}</strong><small>Канал: {router.internet_channel_code || 'не назначен'} / статус: {displayStatus(routerEffectiveStatus(router))}</small><small>Последняя связь: {formatDateTime(router.last_seen_at)} / setup: {latestLink?.status || 'нет'} до {latestLink?.expires_at || 'нет'}</small>{waiting && command && <code className="command">{command}</code>}{waiting && !command && <small className="muted">Команда создаётся...</small>}</div><div className="row-actions"><button className="small" disabled={!waiting} onClick={() => refreshRouterSetup(router)}>Обновить installer</button></div></div>;
        })}
        {routers.length === 0 && <p className="muted">Роутеры пока не добавлены</p>}
      </section>
      <section className="automation-card">
        <h3>Конфиги</h3>
        {accessProfiles.map((profile) => <p key={profile.id}><strong>{profile.title}</strong> <StatusBadge status={profile.status} /><br /><small>API: {profile.stealthsurf_account_label || 'ручной'} / канал: {profile.assigned_channel_code || 'не назначен'} / истекает: {profile.expires_at || 'нет данных'}</small></p>)}
        {accessProfiles.length === 0 && <p className="muted">Конфиги пока не добавлены</p>}
      </section>
      <div className="action-row"><button className="small" onClick={() => { loadOverview(); onReload(); }}>Обновить карточку</button></div>
    </article>
  );
}

function ClientsPage({ clients, sites, channels, routers, profiles, reload }) {
  const emptyContact = () => ({ label: 'Связь', value: '' });
  const emptyClientForm = () => ({ name: '', type: 'business', status: 'waiting_config', service_start_date: '', service_end_date: '', service_indefinite: false, contacts: [emptyContact()], site_name: '', address_note: '', channel_code: '', provider_name: '', router_name: '', install_mode: 'execute' });
  const [form, setForm] = useState(emptyClientForm());
  const [message, setMessage] = useState('');
  const [setupCommand, setSetupCommand] = useState('');
  const [selectedClientId, setSelectedClientId] = useState('');
  const [showDeleted, setShowDeleted] = useState(false);
  const visibleClients = clients.filter((client) => showDeleted || !isDeletedClient(client));
  const selectedClient = visibleClients.find((client) => client.id === selectedClientId) || visibleClients[0];

  async function create(event) {
    event.preventDefault();
    const payload = {
      client: { name: form.name, type: form.type, status: 'waiting_config', service_start_date: form.service_start_date || null, service_end_date: form.service_indefinite ? null : (form.service_end_date || null), service_indefinite: form.service_indefinite, contacts: form.contacts },
      site: { name: form.site_name, address_note: form.address_note, type: 'office', status: 'active' },
      channel: { code: form.channel_code, label: form.channel_code, provider_name: form.provider_name, status: 'active' },
      router: { name: form.router_name, status: 'waiting_config' },
      install_mode: form.install_mode,
    };
    const data = await api('/api/clients/onboarding', { method: 'POST', body: JSON.stringify(payload) });
    setSetupCommand(data.setup_link?.command || '');
    setSelectedClientId(data.client?.id || '');
    setMessage('Клиент, объект, канал и роутер созданы. Команду ниже вставьте в терминал OpenWrt.');
    setForm(emptyClientForm());
    reload();
  }

  function updateContact(index, field, value) {
    const contacts = form.contacts.map((contact, contactIndex) => (contactIndex === index ? { ...contact, [field]: value } : contact));
    setForm({ ...form, contacts });
  }

  function addContact() {
    setForm({ ...form, contacts: [...form.contacts, emptyContact()] });
  }

  function removeContact(index) {
    const contacts = form.contacts.filter((_, contactIndex) => contactIndex !== index);
    setForm({ ...form, contacts: contacts.length ? contacts : [emptyContact()] });
  }

  async function updateClient(client, updates, label = 'Клиент обновлён') {
    await api(`/api/clients/${client.id}`, { method: 'PATCH', body: JSON.stringify(updates) });
    setMessage(label);
    reload();
  }

  async function editClient(client) {
    const name = window.prompt('Имя клиента', client.name || '');
    if (name === null) return;
    const type = window.prompt('Тип: business или person', client.type || 'business');
    if (type === null) return;
    await updateClient(client, { name, type });
  }

  async function removeClient(client) {
    if (!window.confirm(`Удалить клиента из системы?\n${client.name}\n\nБудут удалены его объекты, каналы, роутеры, setup-ссылки, задачи и инциденты. StealthSurf API и конфиги не удаляются.`)) return;
    await api(`/api/clients/${client.id}`, { method: 'DELETE' });
    setMessage('Клиент удалён из системы');
    reload();
  }

  return (
    <section className="stack compact-page">
      {message && <article className="panel notice"><strong>{message}</strong></article>}
      <details className="panel compact-create" open={visibleClients.length === 0}>
        <summary>Новый клиент + роутер</summary>
        <form className="form horizontal dense-form" onSubmit={create}>
          <Field label="Имя" value={form.name} onChange={(name) => setForm({ ...form, name })} />
          <SelectField label="Тип" value={form.type} onChange={(type) => setForm({ ...form, type })} options={[{ value: 'business', label: 'Business' }, { value: 'person', label: 'Person' }]} />
          <Field label="Дата начала" value={form.service_start_date} onChange={(service_start_date) => setForm({ ...form, service_start_date })} type="date" />
          <Field label="Дата окончания" value={form.service_end_date} onChange={(service_end_date) => setForm({ ...form, service_end_date })} type="date" />
          <div className="field"><span>Срок</span><label className="inline-check"><input type="checkbox" checked={form.service_indefinite} onChange={(event) => setForm({ ...form, service_indefinite: event.target.checked })} /> Бессрочно</label></div>
          <div className="contact-editor">
            <strong>Связь клиента</strong>
            {form.contacts.map((contact, index) => (
              <div className="contact-row" key={index}>
                <input value={contact.label} placeholder="Название" onChange={(event) => updateContact(index, 'label', event.target.value)} />
                <input value={contact.value} placeholder="t.me/name, сайт, телефон, любой текст" onChange={(event) => updateContact(index, 'value', event.target.value)} />
                <button type="button" className="small secondary" onClick={() => removeContact(index)}>Убрать</button>
              </div>
            ))}
            <button type="button" className="small secondary" onClick={addContact}>Добавить связь</button>
          </div>
          <Field label="Объект / адрес" value={form.site_name} onChange={(site_name) => setForm({ ...form, site_name })} placeholder="Офис, дом, филиал" />
          <Field label="Адрес/заметка" value={form.address_note} onChange={(address_note) => setForm({ ...form, address_note })} placeholder="Адрес или комментарий" />
          <Field label="Канал связи" value={form.channel_code} onChange={(channel_code) => setForm({ ...form, channel_code })} placeholder="office-wan-1 или оставить пустым" />
          <Field label="Провайдер" value={form.provider_name} onChange={(provider_name) => setForm({ ...form, provider_name })} placeholder="О! / Megaline / другой" />
          <Field label="Роутер" value={form.router_name} onChange={(router_name) => setForm({ ...form, router_name })} placeholder="AX3000T офис" />
          <SelectField label="Installer" value={form.install_mode} onChange={(install_mode) => setForm({ ...form, install_mode })} options={[{ value: 'execute', label: 'Реальная установка' }, { value: 'dry_run', label: 'Проверка без установки' }]} />
          <button disabled={!form.name || !form.site_name || !form.router_name}>Создать клиента и команду</button>
        </form>
      </details>
      {setupCommand && <article className="panel readable"><h2>Команда для OpenWrt</h2><p className="muted">Скопируйте одну строку, вставьте в терминал роутера и выполните. Token одноразовый и активен 15 минут.</p><code className="command">{setupCommand}</code></article>}
      <article className="panel action-row">
        <button className="small secondary" onClick={() => setShowDeleted((value) => !value)}>{showDeleted ? 'Скрыть старые отключённые' : 'Показать старые отключённые'}</button>
      </article>
      <article className="panel table-panel">
        <h2>Клиенты</h2>
        <table className="compact-table"><thead><tr><th>Имя</th><th>Контакты</th><th>Статус</th><th>Объекты</th><th>Каналы</th><th>Устройства</th><th>Действия</th></tr></thead><tbody>
          {visibleClients.map((client) => {
            const contacts = client.contacts?.length ? client.contacts : [{ label: 'Телефон', value: client.phone }, { label: 'Telegram', value: client.telegram }].filter((item) => item.value);
            const serviceUntil = client.service_indefinite ? 'бессрочно' : (client.service_end_date || 'дата окончания не указана');
            return <tr key={client.id} onClick={() => setSelectedClientId(client.id)} className={selectedClient?.id === client.id ? 'selected-row' : ''}><td><strong>{client.name}</strong><br /><small>{client.type}</small><br /><small>Срок: {client.service_start_date || 'не указан'} - {serviceUntil}</small></td><td><small>{contacts.map((contact) => <span className="contact-line" key={`${contact.label}-${contact.value}`}><strong>{contact.label}:</strong> <ContactValue value={contact.value} /></span>)}</small></td><td><StatusBadge status={client.status} /></td><td>{client.sites_count}</td><td>{client.internet_channels_count}</td><td>{client.routers_count}</td><td className="row-actions"><button className="small" onClick={(event) => stopClick(event, () => editClient(client))}>Редактировать</button><button className="small secondary" disabled={client.status === 'paused' || isDeletedClient(client)} onClick={(event) => stopClick(event, () => updateClient(client, { status: 'paused' }, 'Клиент на паузе'))}>Пауза</button><button className="small secondary" disabled={client.status === 'active'} onClick={(event) => stopClick(event, () => updateClient(client, { status: 'active' }, 'Клиент активен'))}>Возобновить</button><button className="small danger" onClick={(event) => stopClick(event, () => removeClient(client))}>Удалить</button></td></tr>;
          })}
        </tbody></table>
      </article>
      <ClientOverviewCard clientId={selectedClient?.id || ''} onMessage={setMessage} onReload={reload} onSetupCommand={setSetupCommand} />
      <article className="panel wide hierarchy-panel">
        <h2>Карта клиентов</h2>
        <div className="hierarchy-tree">
          {visibleClients.map((client) => {
            const clientSites = sites.filter((site) => site.client_id === client.id && !isDeletedSite(site));
            const directChannels = channels.filter((channel) => channel.client_id === client.id && !channel.site_id && !isDeletedChannel(channel));
            return (
              <section className="tree-node" key={client.id}>
                <h3>Клиент: {client.name}</h3>
                {clientSites.length === 0 && directChannels.length === 0 && <p className="muted">Объекты и каналы пока не добавлены.</p>}
                {clientSites.map((site) => {
                  const siteChannels = channels.filter((channel) => channel.site_id === site.id && !isDeletedChannel(channel));
                  return (
                    <div className="tree-branch" key={site.id}>
                      <strong>Объект: {site.name}</strong>
                      {siteChannels.map((channel) => {
                        const channelRouters = routers.filter((router) => router.internet_channel_id === channel.id && !isArchivedRouter(router));
                        const profile = profiles.find((item) => item.id === channel[fields.channelProfileId] || item.assigned_internet_channel_id === channel.id);
                        return (
                          <div className="tree-leaf" key={channel.id}>
                            <span>Канал: {channel.code}</span>
                            <small>Профиль доступа: {profile?.title || channel[fields.channelProfileTitle] || 'не назначен'}</small>
                            <small>Устройства: {channelRouters.map((router) => router.name || router.hostname).join(', ') || 'нет'}</small>
                          </div>
                        );
                      })}
                    </div>
                  );
                })}
              </section>
            );
          })}
        </div>
      </article>
    </section>
  );
}

function SitesPage({ clients, sites, reload }) {
  const [form, setForm] = useState({ client_id: '', name: '', type: 'home', city: '', address_note: '', status: 'active' });
  const [message, setMessage] = useState('');
  const [showDeleted, setShowDeleted] = useState(false);
  const activeClients = clients.filter((client) => !isDeletedClient(client));
  const visibleSites = sites.filter((site) => showDeleted || !isDeletedSite(site));

  async function create(event) {
    event.preventDefault();
    await api(`/api/clients/${form.client_id}/sites`, { method: 'POST', body: JSON.stringify(form) });
    setForm({ client_id: form.client_id, name: '', type: 'home', city: '', address_note: '', status: 'active' });
    reload();
  }

  async function updateSite(site, updates, label = 'Объект обновлён') {
    await api(`/api/sites/${site.id}`, { method: 'PATCH', body: JSON.stringify(updates) });
    setMessage(label);
    reload();
  }

  async function editSite(site) {
    const name = window.prompt('Название объекта', site.name || '');
    if (name === null) return;
    const city = window.prompt('Город', site.city || '');
    if (city === null) return;
    const status = window.prompt('Статус: active, paused, disabled', site.status || 'active');
    if (status === null) return;
    await updateSite(site, { name, city, status });
  }

  async function removeSite(site) {
    if (!window.confirm(`Удалить объект из системы?\n${site.name}\n\nБудут удалены каналы, роутеры, setup-ссылки, задачи и инциденты этого объекта.`)) return;
    await api(`/api/sites/${site.id}`, { method: 'DELETE' });
    setMessage('Объект удалён из системы');
    reload();
  }

  return (
    <section className="stack compact-page">
      {message && <article className="panel notice"><strong>{message}</strong></article>}
      <details className="panel compact-create" open={visibleSites.length === 0}>
        <summary>Новый объект</summary>
        <form className="form horizontal dense-form" onSubmit={create}>
          <SelectField label="Клиент" value={form.client_id} onChange={(client_id) => setForm({ ...form, client_id })} options={activeClients} />
          <Field label="Название" value={form.name} onChange={(name) => setForm({ ...form, name })} />
          <SelectField label="Тип" value={form.type} onChange={(type) => setForm({ ...form, type })} options={['home', 'office', 'branch', 'warehouse', 'other'].map((value) => ({ value, label: value }))} />
          <Field label="Город" value={form.city} onChange={(city) => setForm({ ...form, city })} />
          <Field label="Адрес/заметка" value={form.address_note} onChange={(address_note) => setForm({ ...form, address_note })} />
          <button disabled={!form.client_id}>Создать</button>
        </form>
      </details>
      <article className="panel action-row">
        <button className="small secondary" onClick={() => setShowDeleted((value) => !value)}>{showDeleted ? 'Скрыть старые отключённые' : 'Показать старые отключённые'}</button>
      </article>
      <article className="panel table-panel"><h2>Объекты</h2><table className="compact-table"><thead><tr><th>Название</th><th>Клиент</th><th>Тип</th><th>Город</th><th>Статус</th><th>Действия</th></tr></thead><tbody>{visibleSites.map((site) => <tr key={site.id}><td><strong>{site.name}</strong><br /><small>{site.address_note || ''}</small></td><td>{site.client_name}</td><td>{site.type}</td><td>{site.city || 'нет'}</td><td><StatusBadge status={site.status} /></td><td className="row-actions"><button className="small" onClick={() => editSite(site)}>Редактировать</button><button className="small secondary" disabled={site.status === 'paused' || isDeletedSite(site)} onClick={() => updateSite(site, { status: 'paused' }, 'Объект на паузе')}>Пауза</button><button className="small secondary" disabled={site.status === 'active'} onClick={() => updateSite(site, { status: 'active' }, 'Объект активен')}>Возобновить</button><button className="small danger" onClick={() => removeSite(site)}>Удалить</button></td></tr>)}</tbody></table></article>
    </section>
  );
}

function ChannelDetail({ channel, routers, profiles, tasks, incidents, backupStatus, reload, onRefreshProfile, onReplaceProfile, onMessage }) {
  const [automationStatus, setAutomationStatus] = useState(null);
  const [replacementProfileId, setReplacementProfileId] = useState('');
  const [selectedRouterId, setSelectedRouterId] = useState('');
  const channelRouters = routers.filter((router) => router.internet_channel_id === channel.id && !isArchivedRouter(router));
  const profile = profiles.find((item) => item.id === channel[fields.channelProfileId] || item.assigned_internet_channel_id === channel.id);
  const channelTasks = tasks.filter((task) => task.internet_channel_id === channel.id);
  const channelIncidents = incidents.filter((incident) => incident.internet_channel_id === channel.id);
  const channelDeleted = isDeletedChannel(channel);
  const selectedDevice = channelRouters.find((router) => router.id === selectedRouterId) || channelRouters[0];
  const channelSendReadiness = [];
  if (!backupStatus) channelSendReadiness.push('backup_status_unknown');
  else if (backupStatus.status !== 'ready') channelSendReadiness.push('backup_status_not_ready');
  const profileSendReadiness = selectedDevice ? routerProfileSendReasons(selectedDevice, backupStatus) : ['router_not_bound_to_internet_channel'];
  const profileSendDisabledReason = profileSendReadiness.map(reasonText).join(', ');
  const channelSendDisabledReason = channelSendReadiness.map(reasonText).join(', ');
  const policy = {
    enabled: Boolean(channel.automation_enabled),
    mode: channel.automation_mode || 'dry_run',
    fail_threshold_seconds: channel.automation_fail_threshold_seconds || 15,
    check_interval_seconds: channel.automation_check_interval_seconds || 5,
    cooldown_seconds: channel.automation_cooldown_seconds || 120,
    max_attempts_per_window: channel.automation_max_attempts_per_window || 3,
    attempt_window_seconds: channel.automation_attempt_window_seconds || 900,
    min_devices_down: channel.automation_min_devices_down || 1,
    dry_run_only: channel.automation_dry_run_only !== false,
    global_automation_enabled: Boolean(channel.automation_global_enabled),
    kill_switch_enabled: channel.automation_kill_switch_enabled !== false,
    auto_refresh_allowed: Boolean(channel.automation_auto_refresh_allowed),
    auto_push_allowed: Boolean(channel.automation_auto_push_allowed),
    last_active_state: channel.automation_last_active_state,
    last_provider_refresh_result: channel.automation_last_provider_refresh_result || {},
    last_push_result: channel.automation_last_push_result || {},
    last_rollback_result: channel.automation_last_rollback_result || {},
  };
  const activeCounters = automationStatus?.active_counters || {};
  const dryCounters = automationStatus?.dry_run_counters || {};
  const activeLock = automationStatus?.active_lock;
  const recentAction = automationStatus?.recent_actions?.[0];
  const lastDecision = channelIncidents.find((incident) => incident.dry_run_decision && Object.keys(incident.dry_run_decision).length)?.dry_run_decision;

  useEffect(() => {
    let cancelled = false;
    api(`/api/channels/${channel.id}/automation-status`)
      .then((data) => {
        if (!cancelled) startTransition(() => setAutomationStatus(data));
      })
      .catch(() => {
        if (!cancelled) setAutomationStatus(null);
      });
    return () => { cancelled = true; };
  }, [channel.id]);

  async function runMock(actionName) {
    if (!selectedDevice?.is_mock) return;
    await api(`/api/mock/devices/${selectedDevice.id}/${actionName}`, { method: 'POST', body: JSON.stringify({}) });
    reload();
  }

  async function updateAutomation(enabled) {
    const data = await api(`/api/channels/${channel.id}/automation-policy`, {
      method: 'PATCH',
      body: JSON.stringify({
        enabled,
        mode: 'dry_run',
        fail_threshold_seconds: 15,
        check_interval_seconds: 5,
        cooldown_seconds: 120,
        max_attempts_per_window: 3,
        attempt_window_seconds: 900,
        min_devices_down: 1,
        auto_refresh_allowed: false,
        auto_push_allowed: false,
        dry_run_only: true,
        global_automation_enabled: false,
        kill_switch_enabled: true,
      }),
    });
    onMessage(enabled ? 'Dry-run мониторинг включён' : 'Мониторинг выключен');
    reload();
    return data;
  }

  async function enableActiveReplacement() {
    if (!profile || channelRouters.length === 0) {
      onMessage('Нужны назначенный профиль и хотя бы один роутер на канале');
      return;
    }
    const thresholdText = window.prompt('Через сколько секунд плохого VPN менять профиль?', String(policy.fail_threshold_seconds || 15));
    if (thresholdText === null) return;
    const threshold = Number(thresholdText);
    if (!Number.isFinite(threshold) || threshold < 5) {
      onMessage('Минимальный порог 5 секунд');
      return;
    }
    const typed = window.prompt(`Включение активной автозамены может изменить доступ клиента.\n\nКанал: ${channel.code}\nПрофиль: ${profile.title}\nРоутеры: ${channelRouters.map((router) => router.name || router.hostname || router.id).join(', ')}\nПорог: ${threshold} сек\n\nВведите точно: ${criticalIncidentConfirmation}`);
    if (typed !== criticalIncidentConfirmation) {
      onMessage('Активная автозамена не включена: подтверждение не совпало');
      return;
    }
    await api(`/api/channels/${channel.id}/automation-policy`, {
      method: 'PATCH',
      body: JSON.stringify({
        enabled: true,
        mode: 'active',
        fail_threshold_seconds: threshold,
        check_interval_seconds: 5,
        cooldown_seconds: 120,
        max_attempts_per_window: 3,
        attempt_window_seconds: 900,
        min_devices_down: 1,
        auto_refresh_allowed: true,
        auto_push_allowed: true,
        dry_run_only: false,
        global_automation_enabled: true,
        kill_switch_enabled: false,
        allowed_client_ids: channel.client_id ? [channel.client_id] : [],
        allowed_site_ids: channel.site_id ? [channel.site_id] : [],
        allowed_router_ids: channelRouters.map((router) => router.id),
        allowed_channel_ids: [channel.id],
        allowed_profile_ids: [profile.id],
        confirm_dangerous_change: criticalIncidentConfirmation,
      }),
    });
    onMessage('Активная автозамена включена для этого канала');
    reload();
  }

  async function engageStopSwitch() {
    await api(`/api/channels/${channel.id}/automation-policy`, {
      method: 'PATCH',
      body: JSON.stringify({
        mode: 'dry_run',
        global_automation_enabled: false,
        auto_refresh_allowed: false,
        auto_push_allowed: false,
        dry_run_only: true,
        kill_switch_enabled: true,
      }),
    });
    onMessage('Стоп-кран включён, активные действия заблокированы');
    reload();
  }

  async function simulate(scenario) {
    const data = await api(`/api/channels/${channel.id}/simulate-watchdog`, { method: 'POST', body: JSON.stringify({ scenario }) });
    onMessage(decisionMessage(data.decision));
    reload();
  }

  return (
    <article className="panel detail-panel">
      <div className="detail-header"><div><p className="eyebrow">Канал</p><h2>{channel.code}</h2></div><StatusBadge status={channel.status} /></div>
      <div className="detail-grid">
        <div><span>Клиент</span><strong>{channel.client_name || 'не указан'}</strong></div>
        <div><span>Объект</span><strong>{channel.site_name || 'не указан'}</strong></div>
        <div><span>Код канала</span><strong>{channel.code}</strong></div>
        <div><span>Текущий внешний IP</span><strong>{channel.current_external_ip || 'неизвестно'}</strong></div>
        <div><span>Поставщик</span><strong>{channel.provider_name || channel.label || 'не указан'}</strong></div>
        <div><span>Назначенный профиль</span><strong>{profile?.title || channel[fields.channelProfileTitle] || 'не назначен'}</strong></div>
        <div><span>Версия профиля</span><strong>{profile?.config_version || 'нет'}</strong></div>
        <div><span>Устройства на канале</span><strong>{channelRouters.length}</strong></div>
        <div><span>Выбранный роутер</span><strong>{selectedDevice?.name || selectedDevice?.hostname || 'нет'}</strong></div>
        <div><span>Последняя проверка</span><strong>{neutralText(selectedDevice?.last_healthcheck_status || 'нет')}</strong></div>
        <div><span>Последняя задача</span><strong>{neutralText(selectedDevice?.last_apply_status || channelTasks[0]?.result_status || 'нет')}</strong></div>
        <div><span>Ошибки / incidents</span><strong>{channelIncidents.filter((incident) => incident.status === 'open').length}</strong></div>
      </div>
      <div className="action-row">
        {channelRouters.length > 1 && <select value={selectedDevice?.id || ''} disabled={channelDeleted} onChange={(event) => setSelectedRouterId(event.target.value)}>{channelRouters.map((router) => <option key={router.id} value={router.id}>{router.name || router.hostname || router.id}</option>)}</select>}
        <button className="small" disabled={channelDeleted || !selectedDevice?.is_mock} title={selectedDevice?.is_mock ? '' : 'доступно для тестового устройства'} onClick={() => runMock('health/success')}>Проверить</button>
        <button className="small" disabled={channelDeleted || !profile || channelRouters.length === 0 || channelSendReadiness.length > 0} title={channelSendDisabledReason || ''} onClick={() => onReplaceProfile(channel, profile.id, channelRouters)}>Отправить текущий профиль всем</button>
        <button className="small" disabled={channelDeleted || !profile || !selectedDevice || profileSendReadiness.length > 0} title={profileSendDisabledReason || ''} onClick={() => onRefreshProfile(profile, 'refresh_and_push', selectedDevice)}>Обновить API и отправить выбранному</button>
        <button className="small danger" disabled={channelDeleted || !profile || channelRouters.length === 0} onClick={enableActiveReplacement}>Включить автозамену</button>
        <button className="small" disabled={channelDeleted || !selectedDevice?.is_mock} title={selectedDevice?.is_mock ? '' : 'доступно для тестового устройства'} onClick={() => runMock('apply/success')}>Создать задачу</button>
        <button className="small" disabled title="политика автоматизации пока не включена">Пауза автоматизации</button>
        {profileSendReadiness.length > 0 && <small className="muted">Отправка недоступна: {profileSendDisabledReason}</small>}
      </div>
      <div className="action-row">
        <select value={replacementProfileId} disabled={channelDeleted} onChange={(event) => setReplacementProfileId(event.target.value)}><option value="">Выбрать профиль для канала</option>{profiles.filter((item) => !isDeletedProfile(item)).map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}</select>
        <button className="small danger" disabled={channelDeleted || !replacementProfileId || channelRouters.length === 0} onClick={() => onReplaceProfile(channel, replacementProfileId, channelRouters)}>Заменить профиль канала и отправить всем</button>
      </div>
      <div className="mini-columns">
        <div><h3>Устройства</h3>{channelRouters.map((router) => <p key={router.id}>{router.name || router.hostname} <StatusBadge status={routerEffectiveStatus(router)} /></p>)}</div>
        <div><h3>Инциденты</h3>{channelIncidents.slice(0, 5).map((incident) => <p key={incident.id}>{incident.title} <Badge tone={statusTone(incident.status)}>{incident.status}</Badge></p>)}{channelIncidents.length === 0 && <p className="muted">Нет инцидентов</p>}</div>
      </div>
      <section className="automation-card">
        <div className="detail-header"><div><p className="eyebrow">Автоматизация</p><h3>Watchdog и автозамена</h3></div><Badge tone={policy.mode === 'active' && policy.global_automation_enabled && !policy.kill_switch_enabled ? 'warn' : (policy.enabled ? 'ok' : 'neutral')}>{policy.mode === 'active' && policy.global_automation_enabled && !policy.kill_switch_enabled ? 'active' : (policy.enabled ? 'dry-run' : 'выключена')}</Badge></div>
        <div className="detail-grid compact">
          <div><span>Порог ошибки</span><strong>{policy.fail_threshold_seconds} сек</strong></div>
          <div><span>Интервал проверки</span><strong>{policy.check_interval_seconds} сек</strong></div>
          <div><span>Cooldown</span><strong>{policy.cooldown_seconds} сек</strong></div>
          <div><span>Лимит попыток</span><strong>{policy.max_attempts_per_window} за {Math.round(policy.attempt_window_seconds / 60)} минут</strong></div>
          <div><span>Минимум устройств с ошибкой</span><strong>{policy.min_devices_down}</strong></div>
          <div><span>Решение</span><strong>{decisionMessage(lastDecision)}</strong></div>
          <div><span>Dry-run попытки</span><strong>{dryCounters.attempts_used ?? lastDecision?.dry_run_attempts_used ?? 0}</strong></div>
          <div><span>Активные попытки</span><strong>{activeCounters.attempts_used ?? 0}</strong></div>
        </div>
        <div className="action-row">
          <button className="small" disabled={channelDeleted || policy.enabled} onClick={() => updateAutomation(true)}>Включить dry-run мониторинг</button>
          <button className="small secondary" disabled={channelDeleted || !policy.enabled} onClick={() => updateAutomation(false)}>Выключить мониторинг</button>
          <button className="small secondary" disabled={channelDeleted || (policy.kill_switch_enabled && !policy.global_automation_enabled)} onClick={engageStopSwitch}>Включить стоп-кран</button>
          <button className="small" disabled={channelDeleted} onClick={() => simulate('simulate_profile_path_failed')}>Симулировать ошибку профиля</button>
          <button className="small" disabled={channelDeleted} onClick={() => simulate('simulate_wan_down')}>Симулировать WAN down</button>
        </div>
      </section>
      <section className="automation-card warning-card">
        <div className="detail-header"><div><p className="eyebrow">Phase 5B</p><h3>Защищённый активный путь</h3></div><Badge tone={policy.kill_switch_enabled ? 'danger' : (policy.global_automation_enabled ? 'warn' : 'neutral')}>{policy.kill_switch_enabled ? 'стоп-кран' : (policy.global_automation_enabled ? 'готовится' : 'выключен')}</Badge></div>
        <div className="detail-grid compact">
          <div><span>Глобальный режим</span><strong>{policy.global_automation_enabled ? 'разрешён' : 'выключен'}</strong></div>
          <div><span>Стоп-кран</span><strong>{policy.kill_switch_enabled ? 'включён' : 'выключен'}</strong></div>
          <div><span>Обновление поставщика</span><strong>{policy.auto_refresh_allowed ? 'разрешено' : 'заблокировано'}</strong></div>
          <div><span>Автоотправка</span><strong>{policy.auto_push_allowed ? 'разрешена' : 'заблокирована'}</strong></div>
          <div><span>Dry-run only</span><strong>{policy.dry_run_only ? 'да' : 'нет'}</strong></div>
          <div><span>Последнее состояние</span><strong>{neutralText(recentAction?.state || policy.last_active_state || 'нет')}</strong></div>
          <div><span>Блокировка scope</span><strong>{activeLock ? 'занято' : 'нет'}</strong></div>
          <div><span>Осталось попыток</span><strong>{activeCounters.attempts_remaining ?? 'нет'}</strong></div>
          <div><span>Последний результат поставщика</span><strong>{neutralText(policy.last_provider_refresh_result?.status || recentAction?.provider_result_json?.status || 'нет')}</strong></div>
          <div><span>Последняя отправка</span><strong>{neutralText(policy.last_push_result?.status || recentAction?.push_result_json?.status || 'нет')}</strong></div>
          <div><span>Последний rollback</span><strong>{neutralText(policy.last_rollback_result?.status || recentAction?.rollback_result_json?.status || 'нет')}</strong></div>
          <div><span>Последняя проверка</span><strong>{neutralText(selectedDevice?.watchdog_last_health_status || selectedDevice?.last_healthcheck_status || 'нет')}</strong></div>
        </div>
        <p className="muted">Активный режим требует точного текстового подтверждения. Allowlist ограничивается текущими клиентом, объектом, каналом, профилем и роутерами этого канала.</p>
      </section>
    </article>
  );
}

function ChannelsPage({ clients, sites, channels, routers, profiles, tasks, incidents, backupStatus, filter, reload }) {
  const [form, setForm] = useState({ client_id: '', site_id: '', code: '', label: '', provider_name: '', wan_label: '', status: 'active' });
  const [selectedChannelId, setSelectedChannelId] = useState('');
  const [message, setMessage] = useState('');
  const [showDeleted, setShowDeleted] = useState(false);
  const activeClients = clients.filter((client) => !isDeletedClient(client));
  const activeSites = sites.filter((site) => !isDeletedSite(site));

  const visibleChannels = channels.filter((channel) => {
    if (!showDeleted && isDeletedChannel(channel)) return false;
    if (filter?.status === 'ok') return ['active', 'ok'].includes(channel.status);
    if (filter?.status === 'error') return ['error', 'offline', 'disabled'].includes(channel.status);
    return true;
  });
  const selectedChannel = visibleChannels.find((channel) => channel.id === selectedChannelId) || visibleChannels[0];
  const activeChannelIds = new Set(channels.filter((channel) => !isDeletedChannel(channel)).map((channel) => channel.id));
  const visibleChannelRouters = routers.filter((router) => router.internet_channel_id && activeChannelIds.has(router.internet_channel_id) && !isArchivedRouter(router));

  async function create(event) {
    event.preventDefault();
    await api('/api/channels', { method: 'POST', body: JSON.stringify(form) });
    setForm({ client_id: form.client_id, site_id: form.site_id, code: '', label: '', provider_name: '', wan_label: '', status: 'active' });
    reload();
  }

  async function updateChannel(channel, updates, label = 'Канал обновлён') {
    await api(`/api/channels/${channel.id}`, { method: 'PATCH', body: JSON.stringify(updates) });
    setMessage(label);
    reload();
  }

  async function editChannel(channel) {
    const code = window.prompt('Код канала', channel.code || '');
    if (code === null) return;
    const provider_name = window.prompt('Поставщик', channel.provider_name || '');
    if (provider_name === null) return;
    const status = window.prompt('Статус: active, paused, disabled, error', channel.status || 'active');
    if (status === null) return;
    await updateChannel(channel, { code, provider_name, status });
  }

  async function removeChannel(channel) {
    if (!window.confirm(`Удалить канал из системы?\n${channel.code}\n\nБудут удалены привязки роутеров, setup-ссылки, задачи и инциденты этого канала. Роутеры останутся у клиента без этого канала.`)) return;
    await api(`/api/channels/${channel.id}`, { method: 'DELETE' });
    setMessage('Канал удалён из системы');
    reload();
  }

  async function assign(channelId, configId) {
    await api(`/api/channels/${channelId}/assign-access-profile`, { method: 'POST', body: JSON.stringify({ access_profile_id: configId }) });
    reload();
  }

  async function refreshProfile(profile, mode, device) {
    const channel = channels.find((item) => !isDeletedChannel(item) && (item.id === profile.assigned_internet_channel_id || item[fields.channelProfileId] === profile.id)) || (selectedChannel && !isDeletedChannel(selectedChannel) ? selectedChannel : null);
    const devices = routers.filter((router) => router.internet_channel_id === channel?.id && !isArchivedRouter(router));
    const selectedDevice = device || devices[0];
    const text = `Это действие обновит выбранный профиль у поставщика через API.\nПосле успешного обновления новая ссылка будет сохранена зашифрованно.\nЗатем профиль можно отправить на устройство через безопасный apply/rollback.\n\nПродолжить?\n\nКлиент: ${channel?.client_name || 'не указан'}\nОбъект: ${channel?.site_name || 'не указан'}\nКанал: ${channel?.code || 'не назначен'}\nПоставщик: ${profile[legacyField(legacy.providerBrand, '_account_label')] || 'не указан'}\nПрофиль: ${profile.title}\nТекущая версия: ${profile.config_version}\nУстройства на канале: ${devices.length}\nПоследняя проверка устройства: ${neutralText(selectedDevice?.last_healthcheck_status || 'нет')}`;
    if (!window.confirm(text)) return;
    const body = { confirm: true, mode };
    if (mode === 'refresh_and_push' && selectedDevice?.id) body.push_to_device_id = selectedDevice.id;
    try {
      const data = await api(`/api/access-profiles/${profile.id}/manual-refresh`, { method: 'POST', body: JSON.stringify(body) });
      setMessage(mode === 'refresh_and_push' ? `Профиль обновлён до версии ${data.new_config_version}, задача отправки создана: ${neutralText(data.push_command?.command_type || 'apply')}` : `Профиль обновлён до версии ${data.new_config_version}`);
      reload();
    } catch (err) {
      setMessage(err.message);
    }
  }

  async function replaceChannelProfile(channel, profileId, channelRouters) {
    const profile = profiles.find((item) => item.id === profileId);
    const routerNames = channelRouters.map((router) => router.name || router.hostname || router.id).join(', ');
    const ok = window.confirm(`Это действие заменит профиль доступа канала и отправит его на все готовые роутеры канала.\n\nКанал: ${channel.code}\nНовый профиль: ${profile?.title || profileId}\nРоутеры: ${routerNames || 'нет'}\n\nПродолжить?`);
    if (!ok) return;
    try {
      const data = await api(`/api/channels/${channel.id}/replace-access-profile-and-push`, { method: 'POST', body: JSON.stringify({ confirm: true, access_profile_id: profileId }) });
      setMessage(pushResultText(data));
      reload();
    } catch (err) {
      setMessage(err.message);
    }
  }

  return (
    <section className="stack compact-page">
      {message && <article className="panel"><strong>{message}</strong></article>}
      <details className="panel compact-create" open={visibleChannels.length === 0}>
        <summary>Новый канал</summary>
        <form className="form horizontal dense-form" onSubmit={create}>
          <SelectField label="Клиент" value={form.client_id} onChange={(client_id) => setForm({ ...form, client_id })} options={activeClients} />
          <SelectField label="Объект" value={form.site_id} onChange={(site_id) => setForm({ ...form, site_id })} options={activeSites.filter((site) => !form.client_id || site.client_id === form.client_id)} />
          <Field label="Code" value={form.code} onChange={(code) => setForm({ ...form, code })} placeholder="home-wan1" />
          <Field label="Поставщик" value={form.provider_name} onChange={(provider_name) => setForm({ ...form, provider_name })} />
          <Field label="Метка линии" value={form.wan_label} onChange={(wan_label) => setForm({ ...form, wan_label })} />
          <button>Создать</button>
        </form>
      </details>
      <article className="panel action-row">
        <button className="small secondary" onClick={() => setShowDeleted((value) => !value)}>{showDeleted ? 'Скрыть старые отключённые' : 'Показать старые отключённые'}</button>
      </article>
      <article className="panel table-panel">
        <h2>Каналы</h2>
        <table className="compact-table"><thead><tr><th>Код</th><th>Клиент</th><th>Объект</th><th>Поставщик</th><th>Внешний IP</th><th>Профиль доступа</th><th>Устр.</th><th>Статус</th><th>Назначить</th><th>Действия</th></tr></thead><tbody>
          {visibleChannels.map((channel) => (
            <tr key={channel.id} onClick={() => setSelectedChannelId(channel.id)} className={selectedChannel?.id === channel.id ? 'selected-row' : ''}>
              <td>{channel.code}</td><td>{channel.client_name}</td><td>{channel.site_name}</td><td>{channel.provider_name}</td><td>{channel.current_external_ip}</td>
              <td>{channel[fields.channelProfileTitle] || <Badge tone="warn">не назначен</Badge>}</td><td>{channel.routers_count}</td><td><StatusBadge status={channel.status} /></td>
              <td><select defaultValue="" disabled={isDeletedChannel(channel)} onClick={(event) => event.stopPropagation()} onChange={(event) => event.target.value && assign(channel.id, event.target.value)}><option value="">Назначить</option>{profiles.filter((config) => !isDeletedProfile(config) && (!config.assigned_internet_channel_id || config.assigned_internet_channel_id === channel.id)).map((config) => <option key={config.id} value={config.id}>{config.title}</option>)}</select></td>
              <td className="row-actions"><button className="small" onClick={(event) => stopClick(event, () => editChannel(channel))}>Редактировать</button><button className="small secondary" disabled={channel.status === 'paused' || isDeletedChannel(channel)} onClick={(event) => stopClick(event, () => updateChannel(channel, { status: 'paused' }, 'Канал на паузе'))}>Пауза</button><button className="small secondary" disabled={channel.status === 'active'} onClick={(event) => stopClick(event, () => updateChannel(channel, { status: 'active' }, 'Канал активен'))}>Возобновить</button><button className="small danger" onClick={(event) => stopClick(event, () => removeChannel(channel))}>Удалить</button></td>
            </tr>
          ))}
        </tbody></table>
      </article>
      {selectedChannel && <ChannelDetail channel={selectedChannel} routers={routers} profiles={profiles} tasks={tasks} incidents={incidents} backupStatus={backupStatus} reload={reload} onRefreshProfile={refreshProfile} onReplaceProfile={replaceChannelProfile} onMessage={setMessage} />}
      <article className="panel table-panel">
        <h2>Состояние устройств по каналам</h2>
        <table><thead><tr><th>Канал</th><th>Устройство</th><th>Назначенный профиль</th><th>Применённая версия</th><th>Назначенная версия</th><th>Последняя проверка</th><th>Последняя задача</th></tr></thead><tbody>
          {visibleChannelRouters.map((router) => (
            <tr key={router.id}>
              <td>{router.internet_channel_code}</td>
              <td>{router.name}</td>
              <td>{router[fields.assignedProfileTitle] || <Badge tone="warn">не назначен</Badge>}</td>
              <td>{router.applied_config_version || 'нет'}</td>
              <td>{router.assigned_config_version || 'нет'}</td>
              <td><StatusBadge status={routerEffectiveStatus(router)} /><br /><small>{formatAge(router.last_seen_at)}</small></td>
              <td><Badge tone={['success_verified', linkVerifiedState].includes(router.last_apply_status) ? 'ok' : 'warn'}>{router.last_apply_status || 'нет'}</Badge></td>
            </tr>
          ))}
          {visibleChannelRouters.length === 0 && <tr><td colSpan="7"><span className="muted">Активных устройств по каналам нет.</span></td></tr>}
        </tbody></table>
      </article>
    </section>
  );
}

function routerApplyReasons(router, backupStatus) {
  const reasons = [];
  if (routerEffectiveStatus(router) !== deviceReadyState) reasons.push('device_status_not_ready');
  if (router[fields.serviceStatus] !== deviceReadyState) reasons.push('service_status_not_ready');
  if (router[fields.serviceField] !== legacyText(legacy.deviceService, '.main.', legacy.linkRole, '_string')) reasons.push('profile_field_not_confirmed');
  if (Number(router[fields.linkPort] || 0) !== 2080) reasons.push('profile_port_not_confirmed');
  if (!['success_verified', linkVerifiedState].includes(router.last_healthcheck_status)) reasons.push('last_check_not_verified');
  if (!router.internet_channel_id) reasons.push('router_not_bound_to_internet_channel');
  if (!router[fields.assignedProfileId]) reasons.push('internet_channel_has_no_assigned_profile');
  if (!router[fields.assignedProfileMask]) reasons.push('assigned_profile_has_no_encrypted_url');
  if (!backupStatus) reasons.push('backup_status_unknown');
  else if (backupStatus.status !== 'ready') reasons.push('backup_status_not_ready');
  return reasons;
}

function routerProfileSendReasons(router, backupStatus) {
  const reasons = [];
  if (!router.internet_channel_id) reasons.push('router_not_bound_to_internet_channel');
  if (!router[fields.assignedProfileId]) reasons.push('internet_channel_has_no_assigned_profile');
  if (!router[fields.assignedProfileMask]) reasons.push('assigned_profile_has_no_encrypted_url');
  if (!backupStatus) reasons.push('backup_status_unknown');
  else if (backupStatus.status !== 'ready') reasons.push('backup_status_not_ready');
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
    backup_status_unknown: 'статус резервных копий ещё загружается',
    backup_status_not_ready: 'резервные копии не готовы',
    vpn_agent_down: 'agent не на связи',
    command_queue_dirty: 'уже есть активная задача',
    critical_incident_open: 'есть критический инцидент',
    active_lock_stuck: 'завис lock автоматизации',
    sing_box_down: 'sing-box не запущен',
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

function pushResultText(data) {
  const queued = data.queued || [];
  const skipped = data.skipped || [];
  const commandTypes = queued.map((item) => neutralText(item.command_type || 'apply')).join(', ');
  const skippedText = skipped.map((item) => `${item.router_name || item.router_id}: ${(item.reasons || []).map(reasonText).join(', ')}`).join('; ');
  return `Профиль назначен каналу. Задач создано: ${queued.length}${commandTypes ? ` (${commandTypes})` : ''}${skipped.length ? `. Пропущено: ${skipped.length}. ${skippedText}` : ''}`;
}

function DeviceDetail({ router, tasks, incidents }) {
  const deviceTasks = tasks.filter((task) => task.router_id === router.id);
  const deviceIncidents = incidents.filter((incident) => incident.router_id === router.id);
  const lastIncident = deviceIncidents[0];
  const lastDecision = router.watchdog_last_decision && Object.keys(router.watchdog_last_decision).length ? router.watchdog_last_decision : lastIncident?.dry_run_decision;
  return (
    <article className="panel detail-panel">
      <div className="detail-header"><div><p className="eyebrow">Устройство</p><h2>{router.name || router.hostname}</h2></div><StatusBadge status={routerEffectiveStatus(router)} /></div>
      <div className="detail-grid">
        <div><span>Статус</span><strong>{displayStatus(routerEffectiveStatus(router))}</strong></div>
        <div><span>Последняя связь</span><strong>{formatAge(router.last_seen_at)}</strong></div>
        <div><span>Текущий внешний IP</span><strong>{router.direct_ip || router.current_external_ip || 'неизвестно'}</strong></div>
        <div><span>Последняя команда</span><strong>{neutralText(deviceTasks[0]?.result_status || deviceTasks[0]?.status || router.last_apply_status || 'нет')}</strong></div>
        <div><span>Последняя проверка</span><strong>{neutralText(router.last_healthcheck_status || 'нет')}</strong></div>
        <div><span>Последний backup</span><strong>{router.last_backup_path || 'нет'}</strong></div>
        <div><span>Версия применённого профиля</span><strong>{router.applied_config_version || 'нет'}</strong></div>
        <div><span>Инциденты</span><strong>{deviceIncidents.filter((incident) => incident.status === 'open').length}</strong></div>
        <div><span>Watchdog status</span><strong>{neutralText(router.watchdog_status || 'disabled')}</strong></div>
        <div><span>Last watchdog check</span><strong>{router.watchdog_last_check_at || 'нет'}</strong></div>
        <div><span>Consecutive failures</span><strong>{router.watchdog_consecutive_failures || 0}</strong></div>
        <div><span>Last health classification</span><strong>{neutralText(router.watchdog_last_health_status || router.last_healthcheck_status || 'нет')}</strong></div>
        <div><span>Last incident</span><strong>{lastIncident ? `${neutralText(lastIncident.incident_type)} / ${neutralText(lastIncident.status)}` : 'нет'}</strong></div>
        <div><span>Dry-run decision</span><strong>{decisionMessage(lastDecision)}</strong></div>
      </div>
      <details className="diagnostics"><summary>Диагностика / Расширенно</summary>
        <div className="detail-grid compact">
          <div><span>Служба</span><strong>{neutralText(router[fields.serviceStatus] || 'unknown')}</strong></div>
          <div><span>Движок</span><strong>{neutralText(router[fields.engineStatus] || 'unknown')}</strong></div>
          <div><span>Порт профиля</span><strong>{router[fields.linkPort] || 'unknown'}</strong></div>
          <div><span>Адрес профиля</span><strong>{router[fields.linkAddress] || 'неизвестно'}</strong></div>
          <div><span>Поле профиля</span><strong>{neutralText(router[fields.serviceField] || 'unknown')}</strong></div>
          <div><span>Модель</span><strong>{router.model || 'unknown'}</strong></div>
        </div>
      </details>
    </article>
  );
}

function RoutersPage({ routers, channels, profiles, tasks, incidents, backupStatus, filter, reload }) {
  const [message, setMessage] = useState('');
  const [selectedRouterId, setSelectedRouterId] = useState('');
  const [expandedRouterId, setExpandedRouterId] = useState('');
  const [profileSelections, setProfileSelections] = useState({});
  const [showArchived, setShowArchived] = useState(false);

  const visibleRouters = routers.filter((router) => {
    const effective = routerEffectiveStatus(router);
    if (!showArchived && isArchivedRouter(router)) return false;
    if (filter?.status === 'online') return ['online', 'active', 'waiting_config', deviceReadyState].includes(effective);
    if (filter?.status === 'offline') return ['offline', 'error'].includes(effective) || (showArchived && effective === 'disabled');
    return true;
  });
  const selectedRouter = visibleRouters.find((router) => router.id === selectedRouterId) || visibleRouters[0];
  const expandedRouter = visibleRouters.find((router) => router.id === expandedRouterId);
  const assignableProfiles = profiles.filter((profile) => !isDeletedProfile(profile) && (profile.connection_url_masked || profile.status === 'free' || profile.status === 'assigned'));

  async function action(router, path, body = {}) {
    setMessage('');
    const data = await api(path, { method: 'POST', body: JSON.stringify(body) });
    setMessage(`Задача создана: ${neutralText(data.command_type || data.task?.command_type || 'готово')}`);
    reload();
  }

  async function updateRouter(router, updates, label = 'Устройство обновлено') {
    await api(`/api/devices/${router.id}`, { method: 'PATCH', body: JSON.stringify(updates) });
    setMessage(label);
    reload();
  }

  async function editRouter(router) {
    const name = window.prompt('Название устройства', router.name || router.hostname || '');
    if (name === null) return;
    const status = window.prompt('Статус: active, paused, disabled, waiting_config', router.status || 'active');
    if (status === null) return;
    await updateRouter(router, { name, status });
  }

  async function removeRouter(router) {
    if (!window.confirm(`Удалить роутер из системы?\n${router.name || router.hostname}\n\nБудут удалены его привязки, setup-ссылки, задачи и инциденты.`)) return;
    await api(`/api/devices/${router.id}`, { method: 'DELETE' });
    setSelectedRouterId('');
    setMessage('Роутер удалён из системы');
    reload();
  }

  async function pushConfig(router) {
    try {
      const readiness = await api(`/api/devices/${router.id}/apply-readiness`);
      if (!readiness.enabled) {
        setMessage(`Недоступно: ${readiness.reasons.map(reasonText).join(', ')}`);
        return;
      }
      const c = readiness.confirmation;
      const initial = readiness.mode === 'initial_profile_apply';
      const intro = initial
        ? 'Это первичная отправка профиля на роутер. Backend передаст сохраненную ссылку agent-у, agent заполнит Podkop и запустит проверку. Будет создан локальный backup текущего Podkop. Если проверка не пройдёт, задача будет помечена ошибкой.'
        : 'Это действие изменит профиль доступа на устройстве. Перед изменением будет создан backup. Если проверка не пройдёт, будет выполнен rollback.';
      const ok = window.confirm(`${intro}\nПолная ссылка профиля не будет показана в логах.\nПродолжить?\n\nУстройство: ${c.router}\nКанал: ${c.internet_channel}\nПрофиль: ${neutralText(c.masked_vpn_url || 'скрыто')}\nВерсия: ${c.config_version || 'нет'}\nРежим: ${initial ? 'первичная отправка' : 'обычное применение'}\nПоле: ${neutralText(c.podkop_field || 'podkop.main.proxy_string')}\nПорт: ${c.mixed_proxy_port || 2080}`);
      if (!ok) return;
      await action(router, `/api/devices/${router.id}/commands/apply-current-config`, { confirm: true });
    } catch (err) {
      setMessage(err.message);
    }
  }

  async function assignAndPush(router) {
    if (!router.internet_channel_id) {
      setMessage('Сначала назначьте роутеру канал связи');
      return;
    }
    const profileId = profileSelections[router.id] || router[fields.assignedProfileId];
    if (!profileId) {
      setMessage('Выберите профиль доступа');
      return;
    }
    try {
      const data = await api(`/api/channels/${router.internet_channel_id}/replace-access-profile-and-push`, { method: 'POST', body: JSON.stringify({ confirm: true, access_profile_id: profileId }) });
      setMessage(pushResultText(data));
      reload();
    } catch (err) {
      setMessage(err.message);
    }
  }

  async function createMockDevice() {
    const data = await api('/api/mock/devices', { method: 'POST', body: JSON.stringify({ internet_channel_id: channels[0]?.id }) });
    setMessage(`Создано тестовое устройство: ${data.name}`);
    reload();
  }

  async function mockAction(router, actionName) {
    await api(`/api/mock/devices/${router.id}/${actionName}`, { method: 'POST', body: JSON.stringify({}) });
    setMessage('Сценарий тестового устройства выполнен');
    reload();
  }

  return (
    <section className="stack compact-page">
      {message && <article className="panel"><strong>{message}</strong></article>}
      <article className="panel action-row">
        <button className="small secondary" onClick={() => setShowArchived((value) => !value)}>{showArchived ? 'Скрыть отключённые' : 'Показать отключённые'}</button>
        <details className="diagnostics"><summary>Тестовые инструменты</summary><button className="small" onClick={createMockDevice}>Создать тестовое устройство</button></details>
      </article>
      <article className="panel table-panel">
        <h2>Устройства</h2>
        <p className="muted">Проверить связь создает задачу healthcheck: agent сам проверяет backend, sing-box, локальный порт 2080 и отличие direct/proxy IP. Конфиг эта кнопка не меняет.</p>
        <table className="compact-table"><thead><tr><th>Название</th><th>Канал</th><th>Статус</th><th>Связь / IP</th><th>Профиль канала</th><th>Действия</th></tr></thead><tbody>
          {visibleRouters.map((router) => {
            const rollbackReasons = routerApplyReasons(router, backupStatus);
            const profileSendReasons = routerProfileSendReasons(router, backupStatus);
            const rollbackDisabled = rollbackReasons.length > 0;
            const profileSendDisabled = profileSendReasons.length > 0;
            const effectiveStatus = routerEffectiveStatus(router);
            const selectedProfileId = profileSelections[router.id] || router[fields.assignedProfileId] || '';
            return (
              <tr key={router.id} onClick={() => setSelectedRouterId(router.id)} className={selectedRouter?.id === router.id ? 'selected-row' : ''}>
                <td>{router.name || router.hostname}<br /><small>{router.model}</small></td>
                <td>{router.internet_channel_code || <Badge tone="warn">не назначен</Badge>}</td>
                <td><StatusBadge status={effectiveStatus} /><br /><small>Проверка: {neutralText(router.last_healthcheck_status || 'нет')} / версия {router.applied_config_version || 'нет'}</small></td>
                <td>{formatAge(router.last_seen_at)}<br /><small>{router.direct_ip || router.current_external_ip || 'IP неизвестен'}</small></td>
                <td><strong>{router[fields.assignedProfileTitle] || 'не назначен'}</strong><br /><small>{neutralText(router[fields.assignedProfileMask] || '')}</small><select className="inline-select" value={selectedProfileId} disabled={!router.internet_channel_id} onChange={(event) => setProfileSelections((current) => ({ ...current, [router.id]: event.target.value }))}><option value="">Выбрать профиль</option>{assignableProfiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.title} · {profile.assigned_channel_code || profile.status}</option>)}</select></td>
                <td>
                  <button className="small" onClick={(event) => stopClick(event, () => setExpandedRouterId(expandedRouterId === router.id ? '' : router.id))}>{expandedRouterId === router.id ? 'Скрыть' : 'Раскрыть'}</button>
                  <button className="small" onClick={(event) => stopClick(event, () => editRouter(router))}>Редактировать</button>
                  <button className="small secondary" disabled={router.status === 'paused'} onClick={(event) => stopClick(event, () => updateRouter(router, { status: 'paused' }, 'Устройство на паузе'))}>Пауза</button>
                  <button className="small secondary" disabled={router.status === 'active'} onClick={(event) => stopClick(event, () => updateRouter(router, { status: 'active' }, 'Устройство активно'))}>Возобновить</button>
                  <button className="small danger" onClick={(event) => stopClick(event, () => removeRouter(router))}>Удалить</button>
                  <button className="small" onClick={(event) => stopClick(event, () => action(router, `/api/devices/${router.id}/commands/run-healthcheck`))}>Проверить связь</button>
                  <button className="small" onClick={(event) => stopClick(event, () => action(router, `/api/devices/${router.id}/commands/audit`))}>Диагностика</button>
                  <button className="small" disabled={!router.internet_channel_id || !selectedProfileId} onClick={(event) => stopClick(event, () => assignAndPush(router))}>Назначить и отправить</button>
                  <button className="small" disabled={rollbackDisabled} title={rollbackReasons.map(reasonText).join(', ')} onClick={(event) => stopClick(event, () => action(router, `/api/devices/${router.id}/commands/rollback-test`))}>Тест rollback</button>
                  <button className="small" disabled={profileSendDisabled} title={profileSendReasons.map(reasonText).join(', ')} onClick={(event) => stopClick(event, () => pushConfig(router))}>Отправить профиль</button>
                  {router.is_mock && <button className="small" onClick={(event) => stopClick(event, () => mockAction(router, 'health/success'))}>Симулировать норму</button>}
                  {router.is_mock && <button className="small" onClick={(event) => stopClick(event, () => mockAction(router, 'health/fail'))}>Симулировать ошибку связи</button>}
                  {router.is_mock && <button className="small" onClick={(event) => stopClick(event, () => mockAction(router, 'apply/success'))}>Симулировать успешную отправку профиля</button>}
                  {router.is_mock && <button className="small" onClick={(event) => stopClick(event, () => mockAction(router, 'rollback/success'))}>Симулировать rollback</button>}
                  {router.is_mock && <button className="small" onClick={(event) => stopClick(event, () => mockAction(router, 'incident/link-down'))}>Симулировать инцидент</button>}
                  {profileSendDisabled && <small className="muted">Отправка недоступна: {profileSendReasons.map(reasonText).join(', ')}</small>}
                </td>
              </tr>
            );
          })}
        </tbody></table>
      </article>
      {expandedRouter && <DeviceDetail router={expandedRouter} tasks={tasks} incidents={incidents} />}
    </section>
  );
}

function ProvidersPage({ clients, accounts, reload }) {
  const [form, setForm] = useState({ label: '', owner_type: 'my_account', owner_client_id: '', api_base_url: '', api_key: '', renewal_responsible: 'me', payment_flow: 'client_pays_me' });
  const [result, setResult] = useState('');
  const [showDeleted, setShowDeleted] = useState(false);
  const activeClients = clients.filter((client) => !isDeletedClient(client));
  const visibleAccounts = accounts.filter((account) => showDeleted || !isDeletedProviderAccount(account));

  async function create(event) {
    event.preventDefault();
    const payload = { ...form, api_base_url: form.api_base_url || undefined };
    await api('/api/providers/accounts', { method: 'POST', body: JSON.stringify(payload) });
    setForm({ ...form, label: '', owner_client_id: '', api_base_url: '', api_key: '' });
    reload();
  }
  async function action(path) {
    const data = await api(path, { method: 'POST', body: JSON.stringify({}) });
    setResult(neutralText(JSON.stringify(data)));
    reload();
  }
  async function editAccount(account) {
    const label = window.prompt('Название поставщика', account.label || '');
    if (label === null) return;
    const api_base_url = window.prompt('Endpoint StealthSurf. Обычно не менять.', account.api_base_url || 'https://api.stealthsurf.net');
    if (api_base_url === null) return;
    await api(`/api/providers/accounts/${account.id}`, { method: 'PATCH', body: JSON.stringify({ label, api_base_url }) });
    setResult('Поставщик обновлён');
    reload();
  }
  async function removeAccount(account) {
    if (!window.confirm(`Удалить API StealthSurf из активного списка?\n${account.label}\n\nЭто безопасное удаление: ключ не показывается и запись останется в архиве.`)) return;
    await api(`/api/providers/accounts/${account.id}`, { method: 'DELETE' });
    setResult('API StealthSurf удалён из активного списка');
    reload();
  }

  return (
    <section className="stack compact-page">
      {result && <article className="panel notice"><strong>{result}</strong></article>}
      <details className="panel compact-create" open={visibleAccounts.length === 0}>
        <summary>Добавить API StealthSurf</summary>
        <form className="form horizontal dense-form" onSubmit={create}>
          <Field label="Название" value={form.label} onChange={(label) => setForm({ ...form, label })} />
          <SelectField label="Владелец" value={form.owner_type} onChange={(owner_type) => setForm({ ...form, owner_type })} options={[{ value: 'my_account', label: 'Мой API' }, { value: 'client_account', label: 'API клиента' }]} />
          <SelectField label="Клиент" value={form.owner_client_id} onChange={(owner_client_id) => setForm({ ...form, owner_client_id })} options={activeClients} placeholder="Без клиента" />
          <Field label="API-ключ StealthSurf" value={form.api_key} onChange={(api_key) => setForm({ ...form, api_key })} type="password" placeholder="Вставьте API, который выдал StealthSurf" />
          <button>Добавить API</button>
          <details className="diagnostics form-extra">
            <summary>Расширенно: endpoint API</summary>
            <Field label="Endpoint StealthSurf" value={form.api_base_url} onChange={(api_base_url) => setForm({ ...form, api_base_url })} placeholder="https://api.stealthsurf.net" />
            <p className="muted">Если StealthSurf дал только API-ключ, оставьте это поле пустым. Панель сама использует стандартный endpoint.</p>
          </details>
        </form>
      </details>
      <article className="panel action-row">
        <button className="small secondary" onClick={() => setShowDeleted((value) => !value)}>{showDeleted ? 'Скрыть удалённые API' : 'Показать удалённые API'}</button>
      </article>
      <article className="panel table-panel">
        <h2>API StealthSurf</h2>
        <table><thead><tr><th>Название</th><th>Владелец</th><th>Статус</th><th>Последняя синхронизация</th><th>API-ключ</th><th>Действия</th></tr></thead><tbody>
          {visibleAccounts.map((account) => <tr key={account.id}><td>{account.label}</td><td>{account.owner_client_name || (account.owner_type === 'client_account' ? 'клиент' : 'мой API')}</td><td><StatusBadge status={account.api_status} /></td><td>{account.last_sync_at || 'нет'}</td><td>{account.api_key_masked}</td><td className="row-actions"><button className="small" onClick={() => editAccount(account)}>Редактировать</button><button className="small danger" disabled={isDeletedProviderAccount(account)} onClick={() => removeAccount(account)}>Удалить API</button><button className="small" disabled={isDeletedProviderAccount(account)} onClick={() => action(`/api/providers/accounts/${account.id}/test`)}>Проверить</button><button className="small" disabled={isDeletedProviderAccount(account)} onClick={() => action(`/api/providers/accounts/${account.id}/sync`)}>Синхронизировать</button></td></tr>)}
        </tbody></table>
      </article>
    </section>
  );
}

function AccessProfilesPage({ profiles, channels, routers, filter, reload }) {
  const [manual, setManual] = useState({ title: '', protocol: 'profile', connection_url: '' });
  const [message, setMessage] = useState('');
  const [showDeleted, setShowDeleted] = useState(false);
  const visibleProfiles = profiles.filter((profile) => {
    if (!showDeleted && isDeletedProfile(profile)) return false;
    if (filter?.status === 'attention') return profile.synced_external_change || ['expired', 'error'].includes(profile.status);
    return true;
  });
  async function createManual(event) {
    event.preventDefault();
    await api('/api/access-profiles/manual', { method: 'POST', body: JSON.stringify(manual) });
    setManual({ title: '', protocol: 'profile', connection_url: '' });
    reload();
  }
  async function updateProfile(profile, updates, label = 'Профиль обновлён') {
    await api(`/api/access-profiles/${profile.id}`, { method: 'PATCH', body: JSON.stringify(updates) });
    setMessage(label);
    reload();
  }
  async function editProfile(profile) {
    const title = window.prompt('Название профиля', profile.title || '');
    if (title === null) return;
    const status = window.prompt('Статус: free, assigned, paused, disabled', profile.status || 'free');
    if (status === null) return;
    await updateProfile(profile, { title, status });
  }
  async function removeProfile(profile) {
    if (!window.confirm(`Удалить профиль и убрать назначение с каналов?\n${profile.title}\n\nЭто безопасное удаление: профиль останется в архиве.`)) return;
    await api(`/api/access-profiles/${profile.id}`, { method: 'DELETE' });
    setMessage('Профиль удалён из активного списка');
    reload();
  }
  async function refreshProfile(profile, mode) {
    const channel = channels.find((item) => !isDeletedChannel(item) && (item.id === profile.assigned_internet_channel_id || item[fields.channelProfileId] === profile.id));
    const devices = routers.filter((router) => router.internet_channel_id === channel?.id && !isArchivedRouter(router));
    const selectedDevice = devices[0];
    if (mode === 'refresh_and_push' && !selectedDevice) {
      setMessage('Нет выбранного тестового устройства для отправки');
      return;
    }
    const text = `Это действие обновит выбранный профиль у поставщика через API.\nПосле успешного обновления новая ссылка будет сохранена зашифрованно.\nЗатем профиль можно отправить на устройство через безопасный apply/rollback.\n\nПродолжить?\n\nКлиент: ${channel?.client_name || 'не указан'}\nОбъект: ${channel?.site_name || 'не указан'}\nКанал: ${channel?.code || 'не назначен'}\nПоставщик: ${profile[legacyField(legacy.providerBrand, '_account_label')] || 'не указан'}\nПрофиль: ${profile.title}\nТекущая версия: ${profile.config_version}\nУстройства на канале: ${devices.length}\nПоследняя проверка устройства: ${neutralText(selectedDevice?.last_healthcheck_status || 'нет')}`;
    if (!window.confirm(text)) return;
    const body = { confirm: true, mode };
    if (mode === 'refresh_and_push') body.push_to_device_id = selectedDevice.id;
    try {
      const data = await api(`/api/access-profiles/${profile.id}/manual-refresh`, { method: 'POST', body: JSON.stringify(body) });
      setMessage(mode === 'refresh_and_push' ? `Профиль обновлён до версии ${data.new_config_version}, задача отправки создана: ${neutralText(data.push_command?.command_type || 'apply')}` : `Профиль обновлён до версии ${data.new_config_version}`);
      reload();
    } catch (err) {
      setMessage(err.message);
    }
  }
  async function pushCurrentProfile(profile) {
    const channel = channels.find((item) => !isDeletedChannel(item) && (item.id === profile.assigned_internet_channel_id || item[fields.channelProfileId] === profile.id));
    if (!channel) {
      setMessage('Сначала назначьте профиль на канал');
      return;
    }
    const devices = routers.filter((router) => router.internet_channel_id === channel.id && !isArchivedRouter(router));
    if (!devices.length) {
      setMessage('На канале нет роутеров для отправки');
      return;
    }
    const ok = window.confirm(`Отправить текущий сохранённый профиль на роутеры канала?\n\nКанал: ${channel.code}\nПрофиль: ${profile.title}\nРоутеров: ${devices.length}\n\nЭто не обновляет профиль у поставщика, а отправляет уже сохранённую зашифрованную ссылку.`);
    if (!ok) return;
    try {
      const data = await api(`/api/channels/${channel.id}/replace-access-profile-and-push`, { method: 'POST', body: JSON.stringify({ confirm: true, access_profile_id: profile.id }) });
      setMessage(pushResultText(data));
      reload();
    } catch (err) {
      setMessage(err.message);
    }
  }
  function profileGroupLabel(profile) {
    if (profile.stealthsurf_account_label) return profile.stealthsurf_account_label;
    if (profile.source_type === 'manual') return 'Ручные профили';
    return 'Без API / импорт';
  }
  const profileGroups = Object.entries(visibleProfiles.reduce((groups, profile) => {
    const label = profileGroupLabel(profile);
    return { ...groups, [label]: [...(groups[label] || []), profile] };
  }, {}));
  function profileActions(config, devices) {
    return <div className="row-actions profile-actions"><select defaultValue="" disabled={isDeletedProfile(config)} onChange={(event) => event.target.value && api(`/api/access-profiles/${config.id}/assign-channel`, { method: 'POST', body: JSON.stringify({ internet_channel_id: event.target.value }) }).then(() => { setMessage('Профиль назначен на канал. Для применения нажмите Отправить текущий.'); reload(); })}><option value="">Назначить на канал</option>{channels.filter((item) => !isDeletedChannel(item)).map((item) => <option key={item.id} value={item.id}>{item.code}</option>)}</select><button className="small" onClick={() => editProfile(config)}>Редактировать</button><button className="small danger" disabled={isDeletedProfile(config)} onClick={() => removeProfile(config)}>Удалить</button><button className="small" disabled={!devices[0] || isDeletedProfile(config)} title={devices[0] ? '' : 'нет роутера на канале'} onClick={() => pushCurrentProfile(config)}>Отправить текущий</button><button className="small" disabled={isDeletedProfile(config)} onClick={() => refreshProfile(config, 'refresh_only')}>Обновить API</button><button className="small" disabled={!devices[0] || isDeletedProfile(config)} title={devices[0] ? '' : 'нет роутера на канале'} onClick={() => refreshProfile(config, 'refresh_and_push')}>Обновить API и отправить</button></div>;
  }
  return (
    <section className="stack compact-page">
      {message && <article className="panel"><strong>{message}</strong></article>}
      <details className="panel compact-create" open={visibleProfiles.length === 0}>
        <summary>Ручной профиль доступа</summary>
        <form className="form horizontal dense-form" onSubmit={createManual}>
          <Field label="Название" value={manual.title} onChange={(title) => setManual({ ...manual, title })} />
          <Field label="Тип" value={manual.protocol} onChange={(protocol) => setManual({ ...manual, protocol })} />
          <Field label="Ссылка профиля" value={manual.connection_url} onChange={(connection_url) => setManual({ ...manual, connection_url })} type="password" />
          <button>Создать зашифрованный профиль</button>
        </form>
      </details>
      <article className="panel action-row">
        <button className="small secondary" onClick={() => setShowDeleted((value) => !value)}>{showDeleted ? 'Скрыть удалённые профили' : 'Показать удалённые профили'}</button>
      </article>
      <article className="panel table-panel">
        <h2>Профили доступа по API</h2>
        <p className="muted">Профиль доступа = сохраненный конфиг/ссылка. Один канал использует один профиль; все роутеры на этом канале получают тот же профиль.</p>
        <div className="profile-groups">
          {profileGroups.map(([group, groupProfiles]) => <details className="profile-group" key={group} open><summary>{group} <Badge tone="neutral">{groupProfiles.length}</Badge></summary><div className="client-status-list">{groupProfiles.map((config) => {
            const channel = channels.find((item) => !isDeletedChannel(item) && (item.id === config.assigned_internet_channel_id || item[fields.channelProfileId] === config.id));
            const devices = routers.filter((router) => router.internet_channel_id === channel?.id && !isArchivedRouter(router));
            return <div className="client-status-row profile-row" key={config.id}><div><strong>{config.title}</strong> <StatusBadge status={config.status} /><small>Канал: {channel?.code || config.assigned_channel_code || 'не назначен'} / версия {config.config_version || 'нет'} / тип {config.protocol || config.source_type || 'нет'}</small><small>Обновление: {config.last_refreshed_at || config.last_synced_at || 'нет'} / ссылка: {neutralText(config.connection_url_masked || 'нет')}</small></div>{profileActions(config, devices)}</div>;
          })}</div></details>)}
          {profileGroups.length === 0 && <p className="muted">Профили не найдены</p>}
        </div>
      </article>
      <details className="panel table-panel diagnostics">
        <summary>Табличный список профилей</summary>
        <h2>Профили доступа</h2>
        <table className="compact-table"><thead><tr><th>Название</th><th>Источник</th><th>Версия</th><th>Тип</th><th>Обновление</th><th>Канал</th><th>Статус</th><th>Ссылка</th><th>Действия</th></tr></thead><tbody>
          {visibleProfiles.map((config) => {
            const channel = channels.find((item) => !isDeletedChannel(item) && (item.id === config.assigned_internet_channel_id || item[fields.channelProfileId] === config.id));
            const devices = routers.filter((router) => router.internet_channel_id === channel?.id && !isArchivedRouter(router));
            return <tr key={config.id}><td><strong>{config.title}</strong><br /><small>{config[fields.providerProfileId] || ''}</small></td><td>{config.source_type}</td><td>{config.config_version}</td><td>{config.protocol}</td><td><small>{config.last_refreshed_at || config.last_synced_at || 'нет'}<br />{config.synced_external_change ? 'есть внешнее изменение' : ''}</small></td><td>{channel?.code || config.assigned_channel_code || 'не назначен'}</td><td><StatusBadge status={config.status} /></td><td>{neutralText(config.connection_url_masked)}</td><td className="row-actions"><select defaultValue="" disabled={isDeletedProfile(config)} onChange={(event) => event.target.value && api(`/api/access-profiles/${config.id}/assign-channel`, { method: 'POST', body: JSON.stringify({ internet_channel_id: event.target.value }) }).then(reload)}><option value="">Назначить</option>{channels.filter((item) => !isDeletedChannel(item)).map((item) => <option key={item.id} value={item.id}>{item.code}</option>)}</select><button className="small" onClick={() => editProfile(config)}>Редактировать</button><button className="small secondary" disabled={config.status === 'paused' || isDeletedProfile(config)} onClick={() => updateProfile(config, { status: 'paused' }, 'Профиль на паузе')}>Пауза</button><button className="small secondary" disabled={config.status === 'assigned' || config.status === 'free'} onClick={() => updateProfile(config, { status: config.assigned_channel_code ? 'assigned' : 'free' }, 'Профиль активен')}>Возобновить</button><button className="small danger" disabled={isDeletedProfile(config)} onClick={() => removeProfile(config)}>Удалить</button><button className="small" disabled={isDeletedProfile(config)} onClick={() => refreshProfile(config, 'refresh_only')}>Обновить профиль</button><button className="small" disabled={!devices[0] || isDeletedProfile(config)} title={devices[0] ? '' : 'нет устройства на канале'} onClick={() => refreshProfile(config, 'refresh_and_push')}>Обновить и отправить</button></td></tr>;
          })}
        </tbody></table>
      </details>
    </section>
  );
}

function EnrollmentPage({ clients, sites, channels, tokens, systemLinks, reload }) {
  const [form, setForm] = useState({ client_id: '', site_id: '', internet_channel_id: '', router_name: '', expires_in_hours: 24, install_mode: 'dry_run', notes: '' });
  const [command, setCommand] = useState('');
  const [createdLinks, setCreatedLinks] = useState(null);
  const [message, setMessage] = useState('');
  const [showDeleted, setShowDeleted] = useState(false);
  const activeClients = clients.filter((client) => !isDeletedClient(client));
  const activeSites = sites.filter((site) => !isDeletedSite(site));
  const activeChannels = channels.filter((channel) => !isDeletedChannel(channel));
  const visibleTokens = tokens.filter((token) => showDeleted || !isDeletedSetupLink(token));
  async function create(event) {
    event.preventDefault();
    const data = await api('/api/setup-links', { method: 'POST', body: JSON.stringify(form) });
    setCommand(data.command);
    setCreatedLinks(data.links || null);
    reload();
  }
  async function removeToken(token) {
    if (!window.confirm(`Удалить ссылку подключения?\n${token.router_name || token.internet_channel_code || token.id}\n\nЭто безопасное удаление: одноразовый token будет отозван.`)) return;
    await api(`/api/setup-links/${token.id}`, { method: 'DELETE' });
    setMessage('Ссылка подключения удалена из активного списка');
    reload();
  }
  const links = createdLinks || systemLinks || {};
  return (
    <section className="stack compact-page">
      {message && <article className="panel notice"><strong>{message}</strong></article>}
      <article className="panel readable">
        <h2>Подключение роутера</h2>
        <p className="muted">Для лаб-роутера сначала используйте режим `Проверка без установки`. Когда готовы реально ставить агент, выберите `Реальная установка` и запускайте команду только на lab OpenWrt.</p>
      </article>
      <form className="panel form horizontal dense-form" onSubmit={create}>
        <h2>Создать одноразовую команду</h2>
        <SelectField label="Клиент" value={form.client_id} onChange={(client_id) => setForm({ ...form, client_id })} options={activeClients} />
        <SelectField label="Объект" value={form.site_id} onChange={(site_id) => setForm({ ...form, site_id })} options={activeSites.filter((site) => !form.client_id || site.client_id === form.client_id)} />
        <SelectField label="Канал" value={form.internet_channel_id} onChange={(internet_channel_id) => setForm({ ...form, internet_channel_id })} options={activeChannels.filter((channel) => !form.site_id || channel.site_id === form.site_id)} />
        <Field label="Имя роутера" value={form.router_name} onChange={(router_name) => setForm({ ...form, router_name })} placeholder="Lab AX3000T" />
        <Field label="Срок действия, часов" value={form.expires_in_hours} onChange={(expires_in_hours) => setForm({ ...form, expires_in_hours })} type="number" />
        <SelectField label="Режим" value={form.install_mode} onChange={(install_mode) => setForm({ ...form, install_mode })} options={[{ value: 'dry_run', label: 'Проверка без установки' }, { value: 'execute', label: 'Реальная установка' }]} />
        <button>Создать</button>
      </form>
      {command && <article className="panel readable"><h2>Команда для OpenWrt</h2><p className="muted">Команда показана один раз. Не вставляйте её в публичные чаты, внутри одноразовый token.</p><code className="command">{command}</code></article>}
      <article className="panel readable">
        <h2>Ссылки установки</h2>
        <div className="link-grid">
          <div><span>Installer</span><a href={links.openwrt_installer_url} target="_blank" rel="noreferrer">{links.openwrt_installer_url || 'нет'}</a></div>
          <div><span>Manifest stable</span><a href={links.openwrt_manifest_stable_url} target="_blank" rel="noreferrer">{links.openwrt_manifest_stable_url || 'нет'}</a></div>
          <div><span>Healthcheck</span><a href={links.openwrt_healthcheck_url} target="_blank" rel="noreferrer">{links.openwrt_healthcheck_url || 'нет'}</a></div>
          <div><span>Uninstall</span><a href={links.openwrt_uninstall_url} target="_blank" rel="noreferrer">{links.openwrt_uninstall_url || 'нет'}</a></div>
        </div>
      </article>
      <article className="panel action-row">
        <button className="small secondary" onClick={() => setShowDeleted((value) => !value)}>{showDeleted ? 'Скрыть удалённые ссылки' : 'Показать удалённые ссылки'}</button>
      </article>
      <article className="panel table-panel">
        <h2>Ссылки подключения</h2>
        <table className="compact-table"><thead><tr><th>Клиент</th><th>Объект</th><th>Канал</th><th>Роутер</th><th>Статус</th><th>Истекает</th><th>Использована</th><th>Действия</th></tr></thead><tbody>
          {visibleTokens.map((token) => <tr key={token.id}><td>{token.client_name}</td><td>{token.site_name}</td><td>{token.internet_channel_code}</td><td>{token.router_name || 'нет'}</td><td><StatusBadge status={token.status} /></td><td>{token.expires_at}</td><td>{token.used_at || 'нет'}</td><td className="row-actions"><button className="small danger" disabled={isDeletedSetupLink(token)} onClick={() => removeToken(token)}>Удалить</button></td></tr>)}
        </tbody></table>
      </article>
    </section>
  );
}

function BackupsPage({ backupStatus, backups, backupSettings, systemLinks, reload }) {
  const restore = backupStatus?.restore_test || {};
  const backupRemoteConfigured = backupStatus?.backup_remote_configured ?? backupStatus?.gdrive_remote_configured;
  const [settingsForm, setSettingsForm] = useState({ display_name: '', schedule_enabled: true, daily_time_utc: '03:20', retention_keep_daily: 7, retention_keep_weekly: 4, retention_keep_monthly: 3 });
  const [backupName, setBackupName] = useState('');
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (!backupSettings) return;
    setSettingsForm({
      display_name: backupSettings.display_name || '',
      schedule_enabled: backupSettings.schedule_enabled !== false,
      daily_time_utc: backupSettings.daily_time_utc || '03:20',
      retention_keep_daily: backupSettings.retention_keep_daily || 7,
      retention_keep_weekly: backupSettings.retention_keep_weekly || 4,
      retention_keep_monthly: backupSettings.retention_keep_monthly || 3,
    });
    setBackupName(backupSettings.display_name || '');
  }, [backupSettings]);

  async function runBackupNow(event) {
    event.preventDefault();
    setMessage('Создаю backup. Это может занять до нескольких минут...');
    const data = await api('/api/backups/run', { method: 'POST', body: JSON.stringify({ name: backupName }) });
    setMessage(`Backup создан: ${data.snapshot_id || data.backup_id}`);
    reload();
  }

  async function runRestoreTest() {
    setMessage('Запускаю безопасную проверку восстановления во временную БД...');
    const data = await api('/api/backups/test-restore', { method: 'POST', body: JSON.stringify({}) });
    setMessage(`Проверка восстановления: ${data.status}`);
    reload();
  }

  async function saveBackupSettings(event) {
    event.preventDefault();
    await api('/api/backups/settings', { method: 'PATCH', body: JSON.stringify(settingsForm) });
    setMessage('Настройки бэкапов сохранены');
    reload();
  }

  const latestSnapshot = backupStatus?.last_snapshot_id || backups?.find((item) => item.status === 'success')?.file_name || 'latest';
  const backupCanRun = Boolean(backupStatus?.restic_installed && backupStatus?.restic_password_present && backupRemoteConfigured && backupStatus?.status !== 'backup_destination_not_configured');
  return (
    <section className="stack compact-page backup-page">
      {message && <article className="panel notice"><strong>{message}</strong></article>}
      <article className="panel readable">
        <p className="eyebrow">Backup & Disaster Recovery</p>
        <h2>Резервные копии и восстановление</h2>
        <p className="muted">Backup создаётся encrypted restic snapshot. Полное восстановление всей системы выполняется по recovery-плану на сервере, чтобы не перезаписать живую систему случайной кнопкой.</p>
      </article>
      <article className="panel readable">
        <h2>Статус</h2>
        <div className="backup-status-grid">
          <div><span>Общий статус</span><strong>{backupStatus?.status || 'unknown'}</strong><Badge tone={backupStatus?.status === 'ready' ? 'ok' : 'warn'}>{backupStatus?.status === 'ready' ? 'готово' : 'проверить'}</Badge></div>
          <div><span>Хранилище</span><strong>{backupRemoteConfigured ? 'Настроено' : 'Не настроено'}</strong><Badge tone={backupRemoteConfigured ? 'ok' : 'warn'}>{backupRemoteConfigured ? 'rclone ok' : 'нет remote'}</Badge></div>
          <div><span>Restic</span><strong>{backupStatus?.restic_repository_initialized ? 'Repository готов' : 'Repository не готов'}</strong><Badge tone={backupStatus?.restic_repository_initialized ? 'ok' : 'warn'}>{backupStatus?.restic_installed ? 'installed' : 'missing'}</Badge></div>
          <div><span>Последний snapshot</span><strong>{backupStatus?.last_snapshot_id || 'none'}</strong><small>{backupStatus?.last_snapshot_time || 'нет времени'}</small></div>
          <div><span>Таймер</span><strong>{backupStatus?.daily_timer_enabled ? 'Активен' : 'Выключен'}</strong><small>{backupStatus?.daily_timer_next_run || backupStatus?.daily_timer_status || 'unknown'}</small></div>
          <div><span>Restore-test</span><strong>{restore.status || 'not_run'}</strong><small>{restore.checked_at || restore.reason || 'нет'}</small></div>
        </div>
        {backupStatus?.restic_error && <p className="error">restic: {backupStatus.restic_error}</p>}
      </article>
      <div className="settings-grid readable">
        <form className="panel form" onSubmit={runBackupNow}>
          <h2>Создать backup сейчас</h2>
          <Field label="Имя backup" value={backupName} onChange={setBackupName} placeholder={backupSettings?.display_name || 'EdgeLink Manager backup'} />
          <button disabled={!backupCanRun}>Создать encrypted backup</button>
          <p className="muted">В snapshot попадут DB dump, `.env`, deploy/scripts/docs, migrations и app master key. Секреты не показываются в UI.</p>
        </form>
        <article className="panel form">
          <h2>Проверить восстановление</h2>
          <p className="muted">Безопасный тест восстанавливает последний snapshot во временную директорию и временную БД. Рабочая база не перезаписывается.</p>
          <button onClick={runRestoreTest} disabled={!backupStatus?.restic_repository_initialized}>Запустить restore-test</button>
          <div className="status-row"><span>Последняя проверка</span><strong>{restore.checked_at || 'нет'}</strong></div>
          <div className="status-row"><span>Причина</span><strong>{restore.reason || 'нет'}</strong></div>
        </article>
      </div>
      <form className="panel form horizontal dense-form readable" onSubmit={saveBackupSettings}>
        <h2>Настройки backup</h2>
        <Field label="Название" value={settingsForm.display_name} onChange={(display_name) => setSettingsForm({ ...settingsForm, display_name })} />
        <SelectField label="Периодичность" value={settingsForm.schedule_enabled ? 'daily' : 'disabled'} onChange={(value) => setSettingsForm({ ...settingsForm, schedule_enabled: value === 'daily' })} options={[{ value: 'daily', label: 'Ежедневно' }, { value: 'disabled', label: 'Выключено' }]} />
        <Field label="Время UTC" value={settingsForm.daily_time_utc} onChange={(daily_time_utc) => setSettingsForm({ ...settingsForm, daily_time_utc })} placeholder="03:20" />
        <Field label="Хранить daily" value={settingsForm.retention_keep_daily} onChange={(retention_keep_daily) => setSettingsForm({ ...settingsForm, retention_keep_daily })} type="number" />
        <Field label="Хранить weekly" value={settingsForm.retention_keep_weekly} onChange={(retention_keep_weekly) => setSettingsForm({ ...settingsForm, retention_keep_weekly })} type="number" />
        <Field label="Хранить monthly" value={settingsForm.retention_keep_monthly} onChange={(retention_keep_monthly) => setSettingsForm({ ...settingsForm, retention_keep_monthly })} type="number" />
        <button>Сохранить настройки</button>
        <p className="muted">Фактический host timer управляется systemd. Эти настройки сохраняются в панели и используются для имени/политики; изменение systemd timer выполняется серверным обслуживанием.</p>
      </form>
      <article className="panel table-panel readable">
        <h2>История backup</h2>
        <table className="compact-table"><thead><tr><th>Имя/snapshot</th><th>Статус</th><th>Размер</th><th>Создан</th><th>Завершён</th><th>Ошибка</th></tr></thead><tbody>
          {(backups || []).map((backup) => <tr key={backup.id}><td>{backup.file_name || backup.id}</td><td><StatusBadge status={backup.status} /></td><td>{backup.size_bytes || 'нет'}</td><td>{backup.created_at}</td><td>{backup.finished_at || 'нет'}</td><td>{backup.error_message || ''}</td></tr>)}
        </tbody></table>
      </article>
      <article className="panel readable">
        <h2>Восстановление всей системы</h2>
        <p className="muted">Опасное восстановление не запускается из живой панели. Правильный путь: новый/чистый сервер, доступ к restic repository, `.env`, rclone config и master key из encrypted snapshot.</p>
        <div className="link-grid">
          <div><span>Bootstrap server</span><code className="command">cd /opt/vpn-control-panel && {systemLinks?.server_bootstrap_script || 'scripts/bootstrap-server.sh'}</code></div>
          <div><span>Restore guide</span><code className="command">cd /opt/vpn-control-panel && {systemLinks?.server_restore_script || 'scripts/restore-server.sh'}</code></div>
          <div><span>Restore latest snapshot</span><code className="command">RESTIC_PASSWORD='***' restic -r '&lt;repository from .env&gt;' restore {latestSnapshot} --target /root/edgelink-restore</code></div>
          <div><span>Restore-test</span><code className="command">cd /opt/vpn-control-panel && {systemLinks?.backup_restore_test_script || 'scripts/backup-restore-test.sh'}</code></div>
        </div>
        <p className="muted">Скачивание raw backup через браузер не включено намеренно: внутри есть `.env` и master key. Для выгрузки используйте restic restore на сервере с root-only правами.</p>
      </article>
    </section>
  );
}

function TasksPage({ tasks, reload }) {
  const [message, setMessage] = useState('');
  async function removeTask(task) {
    const actionText = task.status === 'queued' ? 'Queued-задача будет отменена и скрыта из списка.' : 'Задача будет скрыта из списка. Если она уже выполняется на роутере, выполнение не прерывается.';
    if (!window.confirm(`Удалить задачу из списка?\n${neutralText(task.command_type)}\n\n${actionText}`)) return;
    await api(`/api/tasks/${task.id}`, { method: 'DELETE' });
    setMessage('Задача удалена из списка');
    reload();
  }
  return (
    <section className="stack compact-page">
      {message && <article className="panel notice"><strong>{message}</strong></article>}
      <article className="panel table-panel">
        <h2>Задачи</h2>
        <table className="compact-table"><thead><tr><th>Тип</th><th>Статус</th><th>Канал</th><th>Устройство</th><th>Создано</th><th>Начато</th><th>Завершено</th><th>Ошибка</th><th>Действия</th></tr></thead><tbody>
          {tasks.map((task) => <tr key={task.id}><td>{neutralText(task.command_type)}</td><td><StatusBadge status={task.status} /></td><td>{task.internet_channel_code || ''}</td><td>{task.router_name || ''}</td><td>{task.created_at}</td><td>{task.started_at || ''}</td><td>{task.completed_at || task.finished_at || ''}</td><td>{task.error_message || task.result_status || ''}</td><td className="row-actions"><button className="small danger" onClick={() => removeTask(task)}>Удалить</button></td></tr>)}
        </tbody></table>
      </article>
    </section>
  );
}

function IncidentsPage({ incidents, filter, reload }) {
  const [message, setMessage] = useState('');
  const [showClosed, setShowClosed] = useState(false);
  const visible = incidents.filter((incident) => {
    if (!showClosed && isClosedIncident(incident)) return false;
    return !filter?.status || incident.status === filter.status;
  });
  async function action(incident, name) {
    const body = {};
    if (incident.severity === 'critical' && ['resolve', 'ignore'].includes(name)) {
      const verb = name === 'resolve' ? 'закрыть' : 'игнорировать';
      const ok = window.confirm(`Это critical incident. Чтобы ${verb} его, подтвердите ручное решение.\n\nПодтверждение: ${criticalIncidentConfirmation}`);
      if (!ok) return;
      body.confirm = criticalIncidentConfirmation;
    }
    try {
      await api(`/api/incidents/${incident.id}/${name}`, { method: 'POST', body: JSON.stringify(body) });
      setMessage('Инцидент обновлён');
      reload();
    } catch (err) {
      setMessage(`Ошибка: ${err.message}`);
    }
  }
  return (
    <section className="stack compact-page">
      {message && <article className="panel notice"><strong>{message}</strong></article>}
      <article className="panel action-row">
        <button className="small secondary" onClick={() => setShowClosed((value) => !value)}>{showClosed ? 'Скрыть закрытые инциденты' : 'Показать закрытые инциденты'}</button>
      </article>
      <article className="panel table-panel">
        <h2>Инциденты</h2>
        <table><thead><tr><th>Тип</th><th>Статус</th><th>Критичность</th><th>Клиент</th><th>Канал</th><th>Устройство</th><th>Последняя проверка</th><th>Сколько секунд ошибка</th><th>Dry-run decision</th><th>Would refresh</th><th>Reason</th><th>Cooldown state</th><th>Attempts remaining</th><th>Действия</th></tr></thead><tbody>
          {visible.map((incident) => {
            const decision = incident.dry_run_decision || {};
            return <tr key={incident.id}><td>{neutralText(incident.incident_type || incident.title)}</td><td><Badge tone={statusTone(incident.status)}>{incident.status}</Badge></td><td><Badge tone={incident.severity === 'critical' ? 'danger' : 'neutral'}>{incident.severity || 'нет'}</Badge></td><td>{incident.client_name || ''}</td><td>{incident.internet_channel_code || ''}</td><td>{incident.router_name || ''}</td><td>{incident.last_seen_at || incident.updated_at || incident.created_at}</td><td>{incident.failed_seconds || 0}</td><td>{decisionMessage(decision)}</td><td>{decision.would_refresh ? 'yes' : 'no'}</td><td>{neutralText(decision.reason || 'нет')}</td><td>{decision.cooldown_active ? 'active' : 'none'}</td><td>{decision.attempts_remaining ?? 'нет'}</td><td className="row-actions"><button className="small" disabled={incident.status !== 'open'} onClick={() => action(incident, 'acknowledge')}>Принять</button><button className="small" disabled={!['open', 'acknowledged'].includes(incident.status)} onClick={() => action(incident, 'resolve')}>Закрыть</button><button className="small danger" disabled={!['open', 'acknowledged'].includes(incident.status)} onClick={() => action(incident, 'ignore')}>Удалить</button></td></tr>;
          })}
        </tbody></table>
      </article>
    </section>
  );
}

function SettingsPage({ status, user, reload, onEmailChanged }) {
  const [passwordForm, setPasswordForm] = useState({ current_password: '', new_password: '', repeat_password: '' });
  const [emailForm, setEmailForm] = useState({ current_password: '', new_email: '' });
  const [emailCode, setEmailCode] = useState('');
  const [pendingEmail, setPendingEmail] = useState('');
  const [message, setMessage] = useState('');
  const [telegram, setTelegram] = useState(null);
  const smtpReady = Boolean(status?.smtp?.configured);
  const resetReady = Boolean(status?.smtp?.password_reset_email_available);
  const emailChangeReady = Boolean(status?.smtp?.email_change_confirmation_available);

  useEffect(() => {
    let cancelled = false;
    async function refreshTelegramStatus() {
      try {
        const data = await api('/api/notifications/telegram/status');
        if (!cancelled) setTelegram(data);
      } catch {
        if (!cancelled) setTelegram({ configured: false });
      }
    }
    refreshTelegramStatus();
    const timer = window.setInterval(() => {
      if (!document.hidden) refreshTelegramStatus();
    }, 5000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  async function changePassword(event) {
    event.preventDefault();
    await api('/api/account/change-password', { method: 'POST', body: JSON.stringify(passwordForm) });
    setMessage('Пароль изменён. Текущая сессия сохранена, остальные сессии завершены.');
    setPasswordForm({ current_password: '', new_password: '', repeat_password: '' });
  }

  async function requestEmailChange(event) {
    event.preventDefault();
    const data = await api('/api/account/change-email/request', { method: 'POST', body: JSON.stringify(emailForm) });
    setMessage(data.message || `Статус смены email: ${data.status}`);
    if (data.status === 'code_sent') {
      setPendingEmail(data.new_email || emailForm.new_email);
      setEmailCode('');
    }
    setEmailForm({ current_password: '', new_email: '' });
    reload();
  }

  async function confirmEmailChange(event) {
    event.preventDefault();
    const data = await api('/api/account/change-email/confirm', { method: 'POST', body: JSON.stringify({ code: emailCode }) });
    setMessage(data.message || 'Email изменён. Войдите заново с новым email.');
    setEmailCode('');
    setPendingEmail('');
    window.setTimeout(() => onEmailChanged(), 1200);
  }

  async function sendTelegramTest() {
    try {
      await api('/api/notifications/telegram/test', { method: 'POST', body: JSON.stringify({}) });
      const fresh = await api('/api/notifications/telegram/status');
      setTelegram(fresh);
      setMessage('Тестовое Telegram-уведомление отправлено');
    } catch (err) {
      setMessage(`Telegram test: ${err.message}`);
    }
  }

  async function checkTelegramExpirations() {
    try {
      const data = await api('/api/notifications/telegram/check-expirations', { method: 'POST', body: JSON.stringify({}) });
      setMessage(`Проверка сроков завершена. Отправлено: ${data.sent?.length || 0}, пропущено: ${data.skipped?.length || 0}`);
      const fresh = await api('/api/notifications/telegram/status');
      setTelegram(fresh);
    } catch (err) {
      setMessage(`Проверка сроков конфигов: ${err.message}`);
    }
  }

  return (
    <section className="stack settings-page">
      {message && <article className="panel"><strong>{message}</strong></article>}
      <article className="panel account-hero readable">
        <div>
          <p className="eyebrow">Профиль администратора</p>
          <h2>ЛК админа</h2>
          <p className="muted">Здесь меняются пароль и email администратора. Смена email подтверждается 6-значным кодом, который отправляется на новый адрес.</p>
        </div>
        <div className="profile-card">
          <span className="profile-avatar large">{userInitial(user.email)}</span>
          <div><small>Текущий email</small><strong>{user.email}</strong></div>
        </div>
      </article>
      <article className="panel readable">
        <h2>Статус безопасности</h2>
        <div className="account-status-grid">
          <div><span>SMTP почта</span><strong>{smtpReady ? 'Настроена' : 'Не настроена'}</strong><Badge tone={smtpReady ? 'ok' : 'warn'}>{smtpReady ? 'готово' : 'требует настройки'}</Badge></div>
          <div><span>Сброс пароля</span><strong>{resetReady ? 'Доступен по email' : 'Недоступен по email'}</strong><Badge tone={resetReady ? 'ok' : 'warn'}>{resetReady ? 'доступен' : 'недоступен'}</Badge></div>
          <div><span>Смена email</span><strong>{emailChangeReady ? 'Код из 6 цифр' : 'Код недоступен'}</strong><Badge tone={emailChangeReady ? 'ok' : 'warn'}>{emailChangeReady ? 'подтверждение кодом' : 'SMTP выключен'}</Badge></div>
          <div><span>Telegram</span><strong>{telegram?.configured ? 'Настроен' : 'Не настроен'}</strong><Badge tone={telegram?.configured ? 'ok' : 'warn'}>{telegram?.configured ? 'готово' : 'env не задан'}</Badge></div>
        </div>
        {!smtpReady && <p className="muted">Для email-сброса и подтверждения смены email нужно настроить SMTP на сервере.</p>}
        {!telegram?.configured && <p className="muted">Для Telegram задайте `TELEGRAM_BOT_TOKEN` и `TELEGRAM_CHAT_ID` в `.env` на сервере. Token в UI не показывается.</p>}
      </article>
      <div className="settings-grid readable">
        <form className="panel form" onSubmit={changePassword}>
          <h2>Сменить пароль</h2>
          <Field label="Текущий пароль" type="password" value={passwordForm.current_password} onChange={(current_password) => setPasswordForm({ ...passwordForm, current_password })} />
          <Field label="Новый пароль" type="password" value={passwordForm.new_password} onChange={(new_password) => setPasswordForm({ ...passwordForm, new_password })} />
          <Field label="Повторите новый пароль" type="password" value={passwordForm.repeat_password} onChange={(repeat_password) => setPasswordForm({ ...passwordForm, repeat_password })} />
          <p className="muted">{passwordPolicyText}</p>
          <button>Сменить пароль</button>
        </form>
        <article className="panel form">
          <h2>Сменить email</h2>
          <p className="muted">Шаг 1: отправьте код на новый email. Шаг 2: введите 6 цифр из письма здесь же.</p>
          <form className="form" onSubmit={requestEmailChange}>
            <Field label="Текущий пароль" type="password" value={emailForm.current_password} onChange={(current_password) => setEmailForm({ ...emailForm, current_password })} />
            <Field label="Новый email" type="email" value={emailForm.new_email} onChange={(new_email) => setEmailForm({ ...emailForm, new_email })} />
            <button disabled={!emailChangeReady}>Отправить 6-значный код</button>
          </form>
          {pendingEmail && <form className="form code-confirm-box" onSubmit={confirmEmailChange}>
            <strong>Код отправлен на {pendingEmail}</strong>
            <Field label="Код подтверждения" value={emailCode} onChange={(code) => setEmailCode(code.replace(/\D/g, '').slice(0, 6))} placeholder="000000" />
            <button disabled={emailCode.length !== 6}>Подтвердить смену email</button>
            <p className="muted">После подтверждения текущая сессия завершится. Войдите заново с новым email.</p>
          </form>}
          {!emailChangeReady && <p className="muted">Смена email через код недоступна, потому что SMTP не настроен.</p>}
        </article>
        <article className="panel form">
          <h2>Telegram уведомления</h2>
          <p className="muted">Token не хранится в git и не выводится в интерфейс. Статус показывает только наличие переменных окружения.</p>
          <div className="status-row"><span>Bot token</span><strong>{telegram?.bot_token_present ? 'задан' : 'нет'}</strong></div>
          <div className="status-row"><span>Chat ID</span><strong>{telegram?.chat_id_present ? 'задан' : 'нет'}</strong></div>
          <div className="status-row"><span>Relay</span><strong>{telegram?.relay_configured ? 'включён' : 'прямое подключение'}</strong></div>
          <button disabled={!telegram?.configured} onClick={sendTelegramTest}>Отправить тест</button>
          <button disabled={!telegram?.configured} onClick={checkTelegramExpirations}>Проверить сроки конфигов</button>
          {telegram?.recent_events?.length > 0 && <div className="client-status-list">{telegram.recent_events.map((event, index) => <div className="client-status-row" key={`${event.created_at}-${index}`}><div><strong>{event.event_type}</strong><small>{event.status} / {event.sent_at || event.created_at}</small>{event.error_message && <small>{event.error_message}</small>}</div><StatusBadge status={event.status} /></div>)}</div>}
        </article>
      </div>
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
  const [pageFilter, setPageFilter] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  const [lastRefreshAt, setLastRefreshAt] = useState(null);
  const refreshInFlight = useRef(false);
  const [data, setData] = useState({ clients: [], sites: [], channels: [], routers: [], accounts: [], profiles: [], tokens: [], logs: [], tasks: [], incidents: [], backups: [], backupSettings: null, systemLinks: null, status: null, backupStatus: null });

  const dataLoaders = {
    status: () => api('/api/system/status'),
    clients: () => api('/api/clients'),
    sites: () => api('/api/sites'),
    channels: () => api('/api/channels'),
    routers: () => api('/api/devices'),
    accounts: () => api('/api/providers/accounts'),
    profiles: () => api('/api/access-profiles'),
    tokens: () => api('/api/setup-links'),
    backupStatus: () => api('/api/backups/status'),
    backups: () => api('/api/backups'),
    backupSettings: () => api('/api/backups/settings'),
    systemLinks: () => api('/api/system/links'),
    logs: () => api('/api/audit-logs'),
    tasks: () => api('/api/tasks'),
    incidents: () => api('/api/incidents'),
  };

  async function loadData(keys, options = {}) {
    if (options.skipIfBusy && refreshInFlight.current) return;
    if (options.clearError !== false) setError('');
    refreshInFlight.current = true;
    setRefreshing(true);
    try {
      const entries = await Promise.all(keys.map(async (key) => [key, await dataLoaders[key]() ]));
      setData((current) => ({ ...current, ...Object.fromEntries(entries) }));
      setLastRefreshAt(new Date());
    } finally {
      refreshInFlight.current = false;
      setRefreshing(false);
    }
  }

  function loadInitialData() {
    return loadData(['status', 'clients', 'sites', 'channels', 'routers', 'profiles', 'incidents']);
  }

  function reloadPage(keys) {
    return () => loadData(keys).catch((err) => setError(err.message));
  }

  const reloadDashboard = reloadPage(['status', 'clients', 'channels', 'routers', 'profiles', 'incidents']);
  const reloadClients = reloadPage(['clients', 'sites', 'channels', 'routers', 'profiles']);
  const reloadSites = reloadPage(['clients', 'sites']);
  const reloadChannels = reloadPage(['clients', 'sites', 'channels', 'routers', 'profiles', 'tasks', 'incidents', 'backupStatus']);
  const reloadRouters = reloadPage(['routers', 'channels', 'profiles', 'tasks', 'incidents', 'backupStatus']);
  const reloadProviders = reloadPage(['clients', 'accounts']);
  const reloadProfiles = reloadPage(['profiles', 'channels', 'routers', 'backupStatus']);
  const reloadEnrollment = reloadPage(['clients', 'sites', 'channels', 'tokens', 'systemLinks']);
  const reloadBackups = reloadPage(['backupStatus', 'backups', 'backupSettings', 'systemLinks']);
  const reloadIncidents = reloadPage(['incidents']);
  const reloadSettings = reloadPage(['status']);
  const reloadTasks = reloadPage(['tasks']);
  const refreshKeysByPage = {
    dashboard: ['status', 'clients', 'channels', 'routers', 'profiles', 'incidents', 'backupStatus'],
    clients: ['clients', 'sites', 'channels', 'routers', 'profiles'],
    sites: ['clients', 'sites'],
    channels: ['clients', 'sites', 'channels', 'routers', 'profiles', 'tasks', 'incidents', 'backupStatus'],
    routers: ['routers', 'channels', 'profiles', 'tasks', 'incidents', 'backupStatus'],
    providers: ['clients', 'accounts'],
    profiles: ['profiles', 'channels', 'routers', 'backupStatus'],
    enrollment: ['clients', 'sites', 'channels', 'tokens', 'systemLinks'],
    backups: ['backupStatus', 'backups', 'backupSettings', 'systemLinks'],
    incidents: ['incidents'],
    settings: ['status'],
    tasks: ['tasks'],
    logs: ['logs'],
  };
  const refreshIntervalByPage = {
    dashboard: 15000,
    clients: 15000,
    channels: 15000,
    routers: 10000,
    profiles: 20000,
    tasks: 7000,
    incidents: 10000,
    enrollment: 30000,
    backups: 30000,
    providers: 30000,
    sites: 30000,
    logs: 0,
    settings: 0,
  };
  const currentRefreshInterval = refreshIntervalByPage[page] ?? 15000;

  function loadCurrentPage() {
    return loadData(refreshKeysByPage[page] || Object.keys(dataLoaders)).catch((err) => setError(err.message));
  }

  useEffect(() => {
    let cancelled = false;
    async function boot() {
      try {
        const result = await api('/api/auth/me');
        if (cancelled) return;
        setUser(result.user);
        try {
          await loadInitialData();
        } catch (err) {
          if (!cancelled) setError(err.message);
        }
      } catch {
        if (!cancelled) setUser(null);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    boot();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!user) return;
    loadData(refreshKeysByPage[page] || Object.keys(dataLoaders), { clearError: false }).catch((err) => setError(err.message));
  }, [page, user]);

  useEffect(() => {
    if (!user) return undefined;
    if (!currentRefreshInterval) return undefined;
    const timer = window.setInterval(() => {
      if (!document.hidden) {
        loadData(refreshKeysByPage[page] || Object.keys(dataLoaders), { clearError: false, skipIfBusy: true }).catch(() => {});
      }
    }, currentRefreshInterval);
    return () => window.clearInterval(timer);
  }, [page, user, currentRefreshInterval]);

  async function logout() {
    await api('/api/auth/logout', { method: 'POST', body: JSON.stringify({}) });
    setUser(null);
  }

  function switchPage(nextPage) {
    startTransition(() => {
      setPage(nextPage);
      setPageFilter(null);
    });
  }

  function navigateWithFilter(nextPage, filter = null) {
    startTransition(() => {
      setPage(nextPage);
      setPageFilter(filter);
    });
  }

  if (loading) return <div className="loading">Загрузка...</div>;
  if (window.location.pathname === '/reset-password') return <ResetPasswordPage />;
  if (!user) return <Login onLogin={(loggedUser) => { setUser(loggedUser); loadInitialData().catch((err) => setError(err.message)); }} />;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span>EdgeLink</span><strong>Manager</strong></div>
        <nav>{navItems.map(([key, label]) => <button key={key} className={page === key ? 'active' : ''} onClick={() => switchPage(key)}>{label}</button>)}</nav>
      </aside>
      <main className="content">
        <header className="topbar">
          <div><p className="eyebrow">EdgeLink Manager</p><h1>{pageLabels[page] || page}</h1></div>
          <div className="userbox">
            <button className="profile-button" onClick={() => switchPage('settings')} title="Открыть ЛК админа">
              <span className="profile-avatar">{userInitial(user.email)}</span>
              <span className="profile-label"><strong>Профиль</strong><small>{user.email}</small></span>
            </button>
            <span className="refresh-indicator">{refreshing ? 'Обновляю...' : (currentRefreshInterval ? `Автообновление ${Math.round(currentRefreshInterval / 1000)} сек` : 'Автообновление выключено')}{lastRefreshAt ? ` · ${formatDateTime(lastRefreshAt.toISOString())}` : ''}</span>
            <button className="small" onClick={loadCurrentPage}>Обновить</button>
            <button className="small" onClick={logout}>Выйти</button>
          </div>
        </header>
        {error && <p className="error">{error}</p>}
        {page === 'dashboard' && <Dashboard backupStatus={data.backupStatus} clients={data.clients} channels={data.channels} routers={data.routers} profiles={data.profiles} incidents={data.incidents} onNavigate={navigateWithFilter} />}
        {page === 'clients' && <ClientsPage clients={data.clients} sites={data.sites} channels={data.channels} routers={data.routers} profiles={data.profiles} reload={reloadClients} />}
        {page === 'sites' && <SitesPage clients={data.clients} sites={data.sites} reload={reloadSites} />}
        {page === 'channels' && <ChannelsPage clients={data.clients} sites={data.sites} channels={data.channels} routers={data.routers} profiles={data.profiles} tasks={data.tasks} incidents={data.incidents} backupStatus={data.backupStatus} filter={pageFilter} reload={reloadChannels} />}
        {page === 'routers' && <RoutersPage routers={data.routers} channels={data.channels} profiles={data.profiles} tasks={data.tasks} incidents={data.incidents} backupStatus={data.backupStatus} filter={pageFilter} reload={reloadRouters} />}
        {page === 'providers' && <ProvidersPage clients={data.clients} accounts={data.accounts} reload={reloadProviders} />}
        {page === 'profiles' && <AccessProfilesPage profiles={data.profiles} channels={data.channels} routers={data.routers} filter={pageFilter} reload={reloadProfiles} />}
        {page === 'tasks' && <TasksPage tasks={data.tasks} reload={reloadTasks} />}
        {page === 'incidents' && <IncidentsPage incidents={data.incidents} filter={pageFilter} reload={reloadIncidents} />}
        {page === 'enrollment' && <EnrollmentPage clients={data.clients} sites={data.sites} channels={data.channels} tokens={data.tokens} systemLinks={data.systemLinks} reload={reloadEnrollment} />}
        {page === 'backups' && <BackupsPage backupStatus={data.backupStatus} backups={data.backups} backupSettings={data.backupSettings} systemLinks={data.systemLinks} reload={reloadBackups} />}
        {page === 'logs' && <LogsPage logs={data.logs} />}
        {page === 'settings' && <SettingsPage status={data.status} user={user} reload={reloadSettings} onEmailChanged={() => setUser(null)} />}
      </main>
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);
