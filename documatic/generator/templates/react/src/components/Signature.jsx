import React from 'react';

/**
 * Display a function/method signature in a readable format.
 *
 * Props:
 *   func    - FunctionInfo object from docData
 *   compact - If true, show a shorter one-line version
 */
export default function Signature({ func, compact = false }) {
  if (!func) return null;

  const params = func.parameters || [];

  // ParameterKind enum values from the parser:
  // positional_only, positional_or_keyword, var_positional (*args),
  // keyword_only, var_keyword (**kwargs)
  function getParamPrefix(kind) {
    switch (kind) {
      case 'var_positional': return '*';
      case 'var_keyword': return '**';
      default: return '';
    }
  }

  function renderParam(param) {
    const prefix = getParamPrefix(param.kind);
    let text = '';
    if (prefix) text += prefix;
    text += param.name;
    if (param.annotation) text += `: ${param.annotation}`;
    if (param.default !== null && param.default !== undefined) text += ` = ${param.default}`;
    return text;
  }

  if (compact) {
    // Compact one-line signature
    const paramStr = params.map(renderParam).join(', ');
    const returnType = func.return_info?.annotation ? ` -> ${func.return_info.annotation}` : '';
    return (
      <span className="font-mono text-sm">
        <span className="text-primary-600 dark:text-primary-400">{func.name}</span>
        <span className="text-gray-600 dark:text-gray-400">(</span>
        <span className="text-gray-700 dark:text-gray-300">{paramStr}</span>
        <span className="text-gray-600 dark:text-gray-400">)</span>
        {returnType && (
          <span className="text-gray-500 dark:text-gray-500">{returnType}</span>
        )}
      </span>
    );
  }

  // Full multi-line signature
  const returnType = func.return_info?.annotation ? ` -> ${func.return_info.annotation}` : '';

  return (
    <div className="card p-4 overflow-x-auto">
      {func.decorators && func.decorators.length > 0 && (
        <div className="mb-2">
          {func.decorators.map((dec, i) => (
            <div key={i} className="font-mono text-sm text-amber-600 dark:text-amber-400">
              @{dec.name}{dec.args ? `(${dec.args})` : ''}
            </div>
          ))}
        </div>
      )}
      <div className="font-mono text-sm">
        {func.is_async && <span className="text-purple-600 dark:text-purple-400 mr-1">async</span>}
        <span className="text-primary-600 dark:text-primary-400">{func.name}</span>
        <span className="text-gray-600 dark:text-gray-400">(</span>
        {params.length === 0 ? (
          <span className="text-gray-600 dark:text-gray-400">)</span>
        ) : (
          <>
            <ul className="pl-4 mt-1 space-y-0.5">
              {params.map((param) => (
                <li key={param.name}>
                  {getParamPrefix(param.kind) && (
                    <span className="text-gray-500">{getParamPrefix(param.kind)}</span>
                  )}
                  <span className="text-gray-800 dark:text-gray-200">{param.name}</span>
                  {param.annotation && (
                    <span className="text-gray-500 dark:text-gray-500">: {param.annotation}</span>
                  )}
                  {param.default !== null && param.default !== undefined && (
                    <span className="text-gray-500 dark:text-gray-500"> = </span>
                    <span className="text-amber-700 dark:text-amber-300">{param.default}</span>
                  )}
                </li>
              ))}
            </ul>
            <span className="text-gray-600 dark:text-gray-400">)</span>
          </>
        )}
        {returnType && (
          <span className="text-gray-500 dark:text-gray-500">{returnType}</span>
        )}
      </div>
    </div>
  );
}