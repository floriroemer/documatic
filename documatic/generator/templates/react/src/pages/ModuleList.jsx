import React from 'react';
import { Link } from 'react-router-dom';
import { docData } from '../data/docData';

export default function ModuleList() {
  const moduleNames = Object.keys(docData.modules || {}).sort();

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight mb-2">Modules</h1>
        <p className="text-gray-500 dark:text-gray-400">
          All modules in the {docData.project_name} package.
        </p>
      </div>

      <div className="space-y-3">
        {moduleNames.map((name) => {
          const mod = docData.modules[name];
          const numClasses = (mod.classes || []).length;
          const numFunctions = (mod.functions || []).length;
          const numAttrs = (mod.attributes || []).length;

          return (
            <Link
              key={name}
              to={`/modules/${encodeURIComponent(name)}`}
              className="card-hover p-5 block group"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <h3 className="font-mono font-semibold text-gray-900 dark:text-white group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors">
                    {name}
                  </h3>
                  {mod.docstring?.summary && (
                    <p className="text-sm text-gray-500 dark:text-gray-400 mt-1 line-clamp-2">
                      {mod.docstring.summary}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {numClasses > 0 && <span className="badge-green">{numClasses} class{numClasses !== 1 ? 'es' : ''}</span>}
                  {numFunctions > 0 && <span className="badge-blue">{numFunctions} func{numFunctions !== 1 ? 's' : ''}</span>}
                  {numAttrs > 0 && <span className="badge-gray">{numAttrs} attr{numAttrs !== 1 ? 's' : ''}</span>}
                </div>
              </div>
            </Link>
          );
        })}
      </div>

      {moduleNames.length === 0 && (
        <div className="card p-12 text-center">
          <p className="text-gray-500 dark:text-gray-400">No modules found.</p>
        </div>
      )}
    </div>
  );
}