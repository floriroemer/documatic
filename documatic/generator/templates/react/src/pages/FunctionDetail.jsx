import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { docData } from '../data/docData';
import Breadcrumbs from '../components/Breadcrumbs';
import CodeBlock from '../components/CodeBlock';
import Signature from '../components/Signature';

export default function FunctionDetail() {
  const { funcPath } = useParams();
  const fn = docData.functions?.[funcPath];

  if (!fn) {
    return (
      <div className="text-center py-16">
        <h1 className="text-2xl font-bold mb-2">Function Not Found</h1>
        <p className="text-gray-500 dark:text-gray-400 mb-4">
          The function "{funcPath}" does not exist in the documentation.
        </p>
        <Link to="/modules" className="text-primary-600 dark:text-primary-400 hover:underline">
          ← Back to Modules
        </Link>
      </div>
    );
  }

  // Find module and class for breadcrumbs
  const moduleKey = Object.keys(docData.modules || {}).find((k) =>
    docData.modules[k].functions?.some((f) => f.qualname === funcPath)
  );
  const classKey = Object.keys(docData.classes || {}).find((k) =>
    docData.classes[k].methods?.some((m) => m.qualname === funcPath)
  );

  const isMethod = !!fn.parent_class || !!classKey;

  // ParameterKind prefix mapping
  function getParamPrefix(kind) {
    switch (kind) {
      case 'var_positional': return '*';
      case 'var_keyword': return '**';
      default: return '';
    }
  }

  return (
    <div className="prose-doc">
      <Breadcrumbs
        items={[
          { label: 'Modules', to: '/modules' },
          ...(moduleKey ? [{ label: moduleKey, to: `/modules/${encodeURIComponent(moduleKey)}` }] : []),
          ...(classKey ? [{ label: classKey, to: `/classes/${encodeURIComponent(classKey)}` }] : []),
          { label: fn.name },
        ]}
      />

      <h1 className="!mb-4">
        <span className={isMethod ? 'badge-blue' : 'badge-amber'} mr-2 align-middle">
          {isMethod ? 'method' : 'function'}
        </span>
        {fn.name}
      </h1>

      {/* Full signature */}
      <div className="mb-6">
        <Signature func={fn} />
      </div>

      {/* Decorators */}
      {fn.decorators && fn.decorators.length > 0 && (
        <div className="mb-4 flex flex-wrap gap-2">
          {fn.decorators.map((dec) => (
            <span key={dec.name} className="badge-amber">@{dec.name}</span>
          ))}
        </div>
      )}

      {/* Async / Generator / Abstract badges */}
      <div className="mb-4 flex flex-wrap gap-2">
        {fn.is_async && <span className="badge-blue">async</span>}
        {fn.is_generator && <span className="badge-blue">generator</span>}
        {fn.is_abstract && <span className="badge-amber">abstract</span>}
        {fn.overrides && (
          <Link
            to={`/functions/${encodeURIComponent(fn.overrides)}`}
            className="badge-gray hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
            title={`Overrides ${fn.overrides}`}
          >
            overrides {fn.overrides.split('.').pop()}
          </Link>
        )}
      </div>

      {/* Summary */}
      {fn.docstring?.summary && (
        <p className="text-lg text-gray-700 dark:text-gray-300 !mb-2">
          {fn.docstring.summary}
        </p>
      )}

      {fn.docstring?.description && (
        <div className="mb-8 text-gray-600 dark:text-gray-400">
          {fn.docstring.description.split('\n').map((p, i) => (
            <p key={i}>{p}</p>
          ))}
        </div>
      )}

      {/* Source location */}
      {fn.source && (
        <div className="mb-6 text-sm text-gray-500 dark:text-gray-400 font-mono">
          Defined in {fn.source.file}
          {fn.source.line_start && `:${fn.source.line_start}`}
        </div>
      )}

      {/* Parameters */}
      {fn.parameters && fn.parameters.length > 0 && (
        <section className="mb-10">
          <h2>Parameters</h2>
          <div className="card overflow-hidden">
            <table className="doc-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Type</th>
                  <th>Default</th>
                  <th>Description</th>
                </tr>
              </thead>
              <tbody>
                {fn.parameters.map((param) => (
                  <tr key={param.name}>
                    <td className="font-mono text-sm">
                      {getParamPrefix(param.kind)}
                      {param.name}
                    </td>
                    <td className="text-sm">
                      {param.annotation ? (
                        <span className="text-primary-600 dark:text-primary-400 font-mono">{param.annotation}</span>
                      ) : (
                        <span className="text-gray-400">—</span>
                      )}
                    </td>
                    <td className="text-sm">
                      {param.default !== null && param.default !== undefined ? (
                        <code className="font-mono text-amber-700 dark:text-amber-300">{param.default}</code>
                      ) : (
                        <span className="text-gray-400">—</span>
                      )}
                    </td>
                    <td className="text-gray-600 dark:text-gray-400">
                      {fn.docstring?.params?.[param.name] || param.description || ''}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Return type */}
      {fn.return_info && (
        <section className="mb-10">
          <h2>Returns</h2>
          <div className="card p-4">
            {fn.return_info.annotation && (
              <div className="mb-1">
                <span className="text-sm text-gray-500 dark:text-gray-400 mr-1">Type:</span>
                <span className="font-mono text-primary-600 dark:text-primary-400">
                  {fn.return_info.annotation}
                </span>
              </div>
            )}
            {(fn.return_info.description || fn.docstring?.returns) && (
              <p className="text-sm text-gray-600 dark:text-gray-400">
                {fn.return_info.description || fn.docstring?.returns}
              </p>
            )}
          </div>
        </section>
      )}

      {/* Raises */}
      {fn.docstring?.raises && fn.docstring.raises.length > 0 && (
        <section className="mb-10">
          <h2>Raises</h2>
          <div className="space-y-2">
            {fn.docstring.raises.map((r) => (
              <div key={r.exception} className="card p-3">
                <span className="font-mono text-sm text-red-600 dark:text-red-400">{r.exception}</span>
                {r.description && (
                  <span className="text-sm text-gray-600 dark:text-gray-400 ml-2">— {r.description}</span>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Examples */}
      {fn.docstring?.examples && fn.docstring.examples.length > 0 && (
        <section className="mb-10">
          <h2>Examples</h2>
          <div className="space-y-4">
            {fn.docstring.examples.map((ex, i) => (
              <div key={i}>
                {ex.title && <p className="text-sm font-medium mb-2">{ex.title}</p>}
                <CodeBlock code={ex.code} language={ex.language || 'python'} />
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Source code */}
      {fn.source_code && (
        <section className="mb-10">
          <h2>Source Code</h2>
          <CodeBlock code={fn.source_code} language="python" title={fn.name} />
        </section>
      )}

      {/* See Also - now uses SeeAlsoDoc objects with target and description */}
      {fn.see_also && fn.see_also.length > 0 && (
        <section className="mb-10">
          <h2>See Also</h2>
          <div className="space-y-1">
            {fn.see_also.map((ref, i) => (
              <div key={i} className="text-sm">
                {docData.functions?.[ref.target] ? (
                  <Link to={`/functions/${encodeURIComponent(ref.target)}`} className="text-primary-600 dark:text-primary-400 hover:underline font-mono">
                    {ref.target}
                  </Link>
                ) : docData.classes?.[ref.target] ? (
                  <Link to={`/classes/${encodeURIComponent(ref.target)}`} className="text-primary-600 dark:text-primary-400 hover:underline font-mono">
                    {ref.target}
                  </Link>
                ) : (
                  <span className="font-mono text-gray-600 dark:text-gray-400">{ref.target}</span>
                )}
                {ref.description && (
                  <span className="text-gray-500 dark:text-gray-400 ml-2">— {ref.description}</span>
                )}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}