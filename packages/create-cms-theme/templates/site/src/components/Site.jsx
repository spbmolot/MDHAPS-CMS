import Link from 'next/link';
import { brand, formDefinition, link, prefix, project } from '../lib/content';
import { labels } from '../lib/labels';
import Language from './Language';
import RequestForm from './RequestForm';
import Art from './Art';

function Wordmark() {
  return (
    <span className="wordmark" dir="ltr">
      <svg width="34" height="34" viewBox="0 0 36 36" fill="currentColor" aria-hidden="true">
        {project === 'agency' && (
          <path d="M1 33 15 3h6l14 30h-6L18 9 7 33zm10 0 7-15 7 15h-6l-1-3-1 3z" />
        )}
        {project === 'catalog' && (
          <path d="M18 34H2V18A16 16 0 0 1 18 2h16a16 16 0 0 1-16 16h16a16 16 0 0 1-16 16Z" />
        )}
        {project === 'journal' && (
          <path
            d="M2 3h13l3 4 3-4h13v27H21l-3 4-3-4H2Zm4 4v19h9V7zm15 0v19h9V7z"
            fillRule="evenodd"
          />
        )}
      </svg>
      {brand}
    </span>
  );
}

function Arrow() {
  return (
    <svg
      className="arrow"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      aria-hidden="true"
    >
      <path d="M3 12h17m-8-8 8 8-8 8" />
    </svg>
  );
}

function Cards({ data, label, copy }) {
  const { locale, list, records, page } = data;
  const path = link(locale, prefix);
  return (
    <section className="collection">
      {list ? (
        <h1 data-testid="title">{label}</h1>
      ) : (
        <h2>
          <Link href={path}>
            {label} <Arrow />
          </Link>
        </h2>
      )}
      <div className="cards">
        {(list ? records.items : records.items.slice(0, 3)).map((record) => (
          <Link
            className="card"
            key={record.slug}
            href={link(locale, prefix, record.slug)}
            data-testid={'record-' + record.slug}
          >
            <Art slug={record.slug} />
            <div className="card-text">
              <span className="eyebrow">{record.eyebrow}</span>
              <h3>
                {record.title} <Arrow />
              </h3>
              <p>{record.description}</p>
              {record.price && <strong>{record.price}</strong>}
            </div>
          </Link>
        ))}
      </div>
      {list && records.pages > 1 && (
        <nav className="pagination">
          {page > 1 && (
            <Link rel="prev" href={page === 2 ? path : path + '?page=' + (page - 1)}>
              {copy.previous}
            </Link>
          )}
          <span dir="ltr">
            {page} / {records.pages}
          </span>
          {page < records.pages && (
            <Link rel="next" href={path + '?page=' + (page + 1)}>
              {copy.next}
            </Link>
          )}
        </nav>
      )}
    </section>
  );
}

function Story({ data, action, copy, form }) {
  const { item, detail, slug, locale } = data;
  const sections = Array.isArray(item.sections) ? item.sections : [];
  const inquiry = detail ? project !== 'journal' : slug === 'contact';
  return (
    <>
      <section className="hero">
        <div className="hero-text">
          {item.eyebrow && <p className="eyebrow">{item.eyebrow}</p>}
          <h1 data-testid="title">{item.title}</h1>
          <p className="lede">{item.description}</p>
          {item.price && <p className="price">{item.price}</p>}
          {action && (
            <Link className="button" href={action.href}>
              {action.label} <Arrow />
            </Link>
          )}
        </div>
        <Art slug={slug} />
      </section>
      {data.records && data.records.items.length > 0 && (
        <Cards data={data} label={action.label} copy={copy} />
      )}
      {(item.body || sections.length > 0) && (
        <div className="story">
          {item.body && <p className="body-copy">{item.body}</p>}
          {sections.length > 0 && (
            <div className="notes">
              {sections.map((section, index) => (
                <section key={index}>
                  <h2>{section.title}</h2>
                  <p>{section.body}</p>
                </section>
              ))}
            </div>
          )}
        </div>
      )}
      {inquiry && (
        <section className="inquiry" id="request">
          {form ? (
            <RequestForm
              form={form}
              locale={locale}
              subject={detail ? item.title : ''}
              copy={copy}
              key={[locale, slug, form.version].join('/')}
            />
          ) : (
            <p>{copy.offline}</p>
          )}
        </section>
      )}
    </>
  );
}

export default async function Site({ data }) {
  const { slug, locale, menus, paths, list, detail, token } = data;
  const copy = labels[locale];
  const [home, about, contact] = menus;
  const label = home?.listLabel || prefix;
  const collection = { href: link(locale, prefix), label };
  const form =
    !token && (detail ? project !== 'journal' : slug === 'contact')
      ? await formDefinition(locale)
      : null;
  const inquiry = form
    ? { href: '#request', label: form.submit_label[locale] || form.submit_label.en }
    : null;
  const action =
    inquiry ||
    (detail || slug === 'home'
      ? collection
      : slug === 'about' && contact
        ? { href: link(locale, 'contact'), label: contact.menu }
        : null);
  return (
    <div className={'site ' + project}>
      <a className="skip" href="#main">
        {copy.skip}
      </a>
      <header>
        <Link href={link(locale)} aria-label={brand}>
          <Wordmark />
        </Link>
        <nav>
          {home && (
            <Link
              href={link(locale)}
              aria-current={!detail && slug === 'home' ? 'page' : undefined}
            >
              {home.menu}
            </Link>
          )}
          <Link
            data-testid="collection"
            href={collection.href}
            aria-current={list ? 'page' : undefined}
          >
            {label}
          </Link>
          {about && (
            <Link
              href={link(locale, 'about')}
              aria-current={!detail && slug === 'about' ? 'page' : undefined}
            >
              {about.menu}
            </Link>
          )}
          {contact && (
            <Link
              data-testid="contact"
              href={link(locale, 'contact')}
              aria-current={!detail && slug === 'contact' ? 'page' : undefined}
            >
              {contact.menu}
            </Link>
          )}
        </nav>
        <Language locale={locale} paths={paths} label={copy.language} />
      </header>
      <main id="main">
        {list ? (
          <Cards data={data} label={label} copy={copy} />
        ) : (
          <Story data={data} action={action} copy={copy} form={form} />
        )}
      </main>
      <footer>
        <Link href={link(locale)}>
          <Wordmark />
        </Link>
        {contact && (
          <Link className="contact" href={link(locale, 'contact')}>
            {contact.menu} <Arrow />
          </Link>
        )}
      </footer>
    </div>
  );
}
