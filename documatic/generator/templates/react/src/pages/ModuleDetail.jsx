import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { docData } from '../data/docData';
import Breadcrumbs from '../components/Breadcrumbs';
import CodeBlock from '../components/CodeBlock';
import Signature from '../components/Signature';

export default function ModuleDetail() {
  const { modulePath } = useParams();
  const mod = docData.modules?.[modulePath];

  if (!mod) {
    return (
      <div className="text-center py-16">
        <h1 className="text-2xl font-bold mb-2">Module Not Found</h1>
        <p className="text-gray-500 dark:text-gray-400 mb-4">
          The module "{modulePath}" does not exist in the documentation.
        </p>
        <Link to="/modules" className="text-primary-600 dark:text-primary-400 hover:underline">
          ← Back to Modules
        </Link>
      </div>
    );
  }

  const publicClasses = (mod.classes || []).filter(c => c.visibility === 'public');
  const publicFunctions = (mod.functions || []).filter(f => f.visibility === 'public');
  const publicAttrs = (mod.attributes || []).filter(a => a.visibility === 'public');
  const submodules = mod.submodules || [];

  return (
    <div className="prose-doc">
      <Breadcrumbs
        items={[
          { label: 'Modules', to: '/modules' },
          { label: modulePath },
        ]}
      />

      <h1 className="!mb-2">
        <span className="badge-amber mr-2 align-middle">module</span>
        {modulePath}
      </h1>

      {mod.is_package && (
        <div className="mb-2">
          <span className="badge-blue">package</span>
        </div>
      )}

      {mod.file && (
        <p className="text-sm text-gray-500 dark:text-gray-400 !mb-4 font-mono">
          {mod.file}
        </p>
      )}

      {mod.docstring?.summary && (
        <p className="text-lg text-gray-700 dark:text-gray-300 !mb-2">
          {mod.docstring.summary}
        </p>
      )}

      {mod.docstring?.description && (
        <div className="mb-8 text-gray-600 dark:text-gray-400">
          {mod.docstring.description.split('\n').map((p, i) => (
            <p key={i}>{p}</p>
          ))}
        </div>
      )}

      {/* Submodules */}
      {submodules.length > 0 && (
        <section className="mb-10">
          <h2>Submodules</h2>
          <div className="space-y-2">
            {submodules.map((subName) => (
              <Link
                key={subName}
                to={`/modules/${encodeURIComponent(subName)}`}
                className="card-hover p-3 flex items-center justify-between group"
              >
                <span className="font-mono text-sm font-medium text-gray-900 dark:text-white group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors">
                  {subName}
                </span>
                <svg className="w-4 h-4 text-gray-400 group-hover:text-primary-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                </svg>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Attributes */}
      {publicAttrs.length > 0 && (
        <section className="mb-10">
          <h2>Module Attributes</h2>
          <div className="space-y-3">
            {publicAttrs.map((attr) => (
              <div key={attr.name} className="card p-4">
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-mono font-semibold text-gray-900 dark:text-white">
                    {attr.name}
                  </span>
                  {attr.annotation && (
                    <span className="text-sm text-gray-500 dark:text-gray-400">
                      : {attr.annotation}
                    </span>
                  )}
                </div>
                {attr.default !== null && attr.default !== undefined && (
                  <div className="text-sm text-gray-500 dark:text-gray-400">
                    = <code className="font-mono">{attr.default}</code>
                  </div>
                )}
                {attr.docstring?.summary && (
                  <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                    {attr.docstring.summary}
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Classes */}
      {publicClasses.length > 0 && (
        <section className="mb-10">
          <h2>Classes</h2>
          <div className="space-y-3">
            {publicClasses.map((cls) => (
              <Link
                key={cls.qualname}
                to={`/classes/${encodeURIComponent(cls.qualname)}`}
                className="card-hover p-4 block group"
              >
                <div className="flex items-center gap-2 mb-1">
                  <span className="badge-green">class</span>
                  <span className="font-mono font-semibold text-gray-900 dark:text-white group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors">
                    {cls.name}
                  </span>
                  {cls.bases && cls.bases.length > 0 && (
                    <span className="text-sm text-gray-500 dark:text-gray-400">
                      ({cls.bases.join(', ')})
                    </span>
                  )}
                  {cls.is_abstract && <span className="badge-amber">abstract</span>}
                </div>
                {cls.docstring?.summary && (
                  <p className="text-sm text-gray-500 dark:text-gray-400 mt-1 line-clamp-2">
                    {cls.docstring.summary}
                  </p>
                )}
                <div className="flex gap-3 mt-2 text-xs text-gray-500 dark:text-gray-400">
                  {cls.methods && cls.methods.length > 0 && <span>{cls.methods.length} methods</span>}
                  {cls.attributes && cls.attributes.length > 0 && <span>{cls.attributes.length} attributes</span>}
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Functions */}
      {publicFunctions.length > 0 && (
        <section className="mb-10">
          <h2>Functions</h2>
          <div className="space-y-3">
            {publicFunctions.map((fn) => (
              <Link
                key={fn.qualname}
                to={`/functions/${encodeURIComponent(fn.qualname)}`}
                className="card-hover p-4 block group"
              >
                <div className="flex items-center gap-2 mb-1">
                  <Signature func={fn} compact />
                  {fn.is_async && <span className="badge-blue text-xs">async</span>}
                  {fn.is_abstract && <span className="badge-amber text-xs">abstract</span>}
                </div>
                {fn.docstring?.summary && (
                  <p className="text-sm text-gray-500 dark:text-gray-400 mt-1 line-clamp-2">
                    {fn.docstring.summary}
                  </p>
                )}
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}