import React, { useEffect, useRef } from 'react';
import Prism from 'prismjs';
import 'prismjs/components/prism-python';
import 'prismjs/components/prism-javascript';
import 'prismjs/components/prism-jsx';
import 'prismjs/components/prism-typescript';
import 'prismjs/components/prism-bash';
import 'prismjs/components/prism-json';
import 'prismjs/components/prism-css';
import 'prismjs/components/prism-sql';

export default function CodeBlock({ code, language = 'python', title }) {
  const codeRef = useRef(null);

  useEffect(() => {
    if (codeRef.current) {
      Prism.highlightElement(codeRef.current);
    }
  }, [code, language]);

  // Map language names to Prism language identifiers
  const langMap = {
    py: 'python',
    js: 'javascript',
    ts: 'typescript',
    sh: 'bash',
    shell: 'bash',
    yml: 'yaml',
  };
  const prismLang = langMap[language] || language;

  return (
    <div className="rounded-lg overflow-hidden border border-gray-200 dark:border-gray-700 my-4">
      {title && (
        <div className="bg-gray-100 dark:bg-gray-800 px-4 py-2 text-xs font-medium text-gray-500 dark:text-gray-400 border-b border-gray-200 dark:border-gray-700">
          {title}
        </div>
      )}
      <div className="bg-gray-50 dark:bg-gray-900 overflow-x-auto">
        <pre className="!m-0 !p-4 text-sm leading-relaxed">
          <code ref={codeRef} className={`language-${prismLang}`}>
            {code}
          </code>
        </pre>
      </div>
    </div>
  );
}