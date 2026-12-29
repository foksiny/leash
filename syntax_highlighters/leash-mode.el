;;; leash-mode.el --- Major mode for Leash (.lsh)

;;; Commentary:
;; Major mode for Leash, a strongly-typed modern language.

;;; Code:

(defvar leash-mode-hook nil)

(defvar leash-mode-map
  (let ((map (make-keymap)))
    (define-key map (kbd "C-j") 'newline-and-indent)
    map)
  "Keymap for Leash major mode")

(defun leash-mode-indent-setup ()
  "Setup indentation for Leash mode."
  (setq-local indent-tabs-mode nil)
  (setq-local tab-width 4)
  (setq-local leash-indent-level 4))

(add-hook 'leash-mode-hook #'leash-mode-indent-setup)

;;;###autoload
(add-to-list 'auto-mode-alist '("\\.lsh\\'" . leash-mode))

(defconst leash-font-lock-keywords
    (list
     '("\\b\\(fnc\\|def\\|struct\\|union\\|enum\\|class\\|type\\|template\\|macro\\|opdef\\|return\\|if\\|also\\|else\\|unless\\|while\\|with\\|for\\|do\\|foreach\\|loop\\|in\\|imut\\|vec\\|vector\\|matrix\\|this\\|thisop\\|pub\\|priv\\|pubif\\|static\\|stop\\|skip\\|continue\\|empty\\|ignore\\|use\\|import\\|alias\\|works\\|otherwise\\|switch\\|case\\|default\\|unsafe\\|nogc\\|as\\|inline\\|defer\\|error\\|throw\\|self\\|alsou\\|create\\|del\\|delete\\|is\\|isnt\\|extern\\|worker\\|spawn\\|shared\\|fusion\\|thisworker\\|async\\|await\\)\\b" . font-lock-keyword-face)
    ;; Enum member with custom value: MEMBER: type = value
    '("^[ \t]*\\([a-zA-Z_][a-zA-Z0-9_]*\\)[ \t]*:" . (1 font-lock-variable-name-face))
   '("\\b\\(int\\|uint\\|float\\|bool\\|string\\|char\\|void\\|array\\|vec\\|vector\\|matrix\\|hash\\|pointer\\|nonil\\|future\\)\\b\\(?:<[0-9]+>\\)?" . font-lock-type-face)
   ;; Restricted literal type declarations: def Name : type 1, 2, "ok", nil;
   '("\\bdef[ \t]+\\([A-Za-z_][a-zA-Z0-9_]*\\)[ \t]*:[ \t]*\\(type\\)" 1 font-lock-type-face)
   ;; Hash table type: hash<K, V>
   '("\\bhash<[^>]+>" . font-lock-type-face)
   ;; Array types with sizes: int[5], char[n], int[x + y]
   '("\\b\\(int\\|uint\\|float\\|bool\\|string\\|char\\)\\[[^\\]]+\\]" . font-lock-type-face)
   ;; @from native import directive
   '("@from\\s*(" . font-lock-preprocessor-face)
   ;; Multi-type syntax: [int, float]
   ;; Multi-return type syntax: : (int, float)
   '(":[ \t]*([ \t]*\\(int\\|uint\\|float\\|bool\\|string\\|char\\|void\\)[ \t]*\\(,[ \t]*\\(int\\|uint\\|float\\|bool\\|string\\|char\\|void\\)[ \t]*\\)+)" . font-lock-type-face)
   '("\\[[ \t]*\\(int\\|uint\\|float\\|bool\\|string\\|char\\|void\\)[ \t]*\\(,[ \t]*\\(int\\|uint\\|float\\|bool\\|string\\|char\\|void\\)[ \t]*\\)*\\]" . font-lock-type-face)
;; Function pointer types: fnc(int, int) : int
    '("fnc[ \t]*([^) ]*)" . font-lock-type-face)
    ;; Generic type instantiation for static method calls: VecMath<int>.sum(a, b)
    '("\\([A-Z][a-zA-Z0-9_]*\\)<[^>]+>\\." 1 font-lock-function-name-face)
    '("\\b\\(true\\|false\\|null\\|nil\\)\\b" . font-lock-constant-face)
   '("\\b\\(_FILEPATH\\|_FILENAME\\|_PLATFORM\\|_ARGS\\)\\b" . font-lock-constant-face)
    '("self\\(::[a-zA-Z_][a-zA-Z0-9_]*\\)?" . font-lock-constant-face)
    '("thisop\\.typ" . font-lock-builtin-face)
    '("\\b\\(show\\|showb\\|get\\|getint\\|getfloat\\|getstruct\\|keyget\\|set\\|toint\\|tofloat\\|tounion\\|scast\\|tostring\\|cstr\\|lstr\\|normescape\\|sizeof\\|typeof\\|size\\|bsize\\|start\\|end\\|cur\\|name\\|pushb\\|popb\\|pushf\\|popf\\|insert\\|insertv\\|inserta\\|clear\\|remove\\|extend\\|extendv\\|isin\\|rand\\|randf\\|seed\\|choose\\|wait\\|timepass\\|exit\\|exec\\|gc_collect\\|gc_stats\\|File\\|open\\|close\\|read\\|write\\|readln\\|readb\\|writeb\\|readlnb\\|replaceall\\|rewind\\|rename\\|delete\\|inttobytes\\|bytestoint\\|floattobytes\\|bytestofloat\\|getKey\\|keys\\|values\\|push\\|malloc\\|calloc\\|realloc\\|free\\|atoi\\|atol\\|atoll\\|strtol\\|strtoul\\|strtof\\|strtod\\|abs\\|labs\\|abort\\|atexit\\|getenv\\|qsort\\|bsearch\\|printf\\|sprintf\\|snprintf\\|fprintf\\|scanf\\|fscanf\\|sscanf\\|fopen\\|fclose\\|fread\\|fwrite\\|fgets\\|fputs\\|fgetc\\|fputc\\|ungetc\\|fseek\\|ftell\\|rewind\\|rename\\|remove\\|fflush\\|feof\\|perror\\|puts\\|getchar\\|putchar\\|tmpfile\\|setbuf\\|setvbuf\\|popen\\|pclose\\|fileno\\|strlen\\|strcpy\\|strncpy\\|strcat\\|strncat\\|strcmp\\|strncmp\\|strcasecmp\\|strchr\\|strrchr\\|strstr\\|strtok\\|strdup\\|memcpy\\|memmove\\|memset\\|memcmp\\|memchr\\|strpbrk\\|strspn\\|strcspn\\|isalnum\\|isalpha\\|iscntrl\\|isdigit\\|isgraph\\|islower\\|isprint\\|ispunct\\|isspace\\|isupper\\|isxdigit\\|tolower\\|toupper\\|sqrt\\|cbrt\\|fabs\\|ceil\\|floor\\|round\\|trunc\\|exp\\|log\\|log10\\|sin\\|cos\\|tan\\|asin\\|acos\\|atan\\|sinh\\|cosh\\|tanh\\|pow\\|atan2\\|fmod\\|clock\\|difftime\\|time\\|mktime\\|localtime\\|gmtime\\|asctime\\|ctime\\)\\b" . font-lock-builtin-face)
   '("\\b\\(replace\\)\\b" . font-lock-builtin-face)
     '("|>\\|&&\\|||\\|<<\\|>>\\|<>\\|\\+\\+\\|--\\|[+\\-*/%&|^~!<>=]=?\\|<<=\\|>>=\\|&=\\||=\\|\\^=" . font-lock-variable-name-face)
    '("\\?" . font-lock-variable-name-face)
    '(":=" . font-lock-variable-name-face)
   '("\\(&\\|\\*\\|->\\)" . font-lock-type-face)
    '("::" . font-lock-preprocessor-face)
    ;; Hexadecimal: 0xFF, 0xDEAD_BEEF, 0x1.5p3
    '("\\b0[xX][0-9a-fA-F_]+\\(\\.[0-9a-fA-F_]*\\)?\\([pP][+-]?[0-9]+\\)?" . font-lock-constant-face)
    ;; Binary: 0b1010_0101
    '("\\b0[bB][01_]+" . font-lock-constant-face)
    ;; Octal: 0o755
    '("\\b0[oO][0-7_]+" . font-lock-constant-face)
    ;; Scientific notation: 1e10, 2.5E-3, .5
    '("\\b[0-9_]+\\(\\.[0-9_]*\\)?\\([eE][+-]?[0-9]+\\)+" . font-lock-constant-face)
    '("\\b\\.[0-9_]+\\([eE][+-]?[0-9]+\\)+" . font-lock-constant-face)
    ;; Decimal float: 3.14, 1_000.5
    '("\\b[0-9][0-9_]*\\.[0-9_]+\\b" . font-lock-constant-face)
    ;; Decimal integer: 42, 1_000_000
    '("\\b[0-9][0-9_]*\\b" . font-lock-constant-face)
   '("\\bclass\\s*(\\s*\\([A-Z][a-zA-Z0-9_]*\\)\\s*)" . font-lock-type-face)
   ;; Type annotation with parent: : Type(Parent)
   '(":\\s*\\([A-Z][a-zA-Z0-9_]*\\)\\s*(\\s*\\([A-Z][a-zA-Z0-9_]*\\)\\s*)" . font-lock-type-face)
   '("\\(?:<\\|,\\|->\\)[ \t]*\\([A-Z][a-zA-Z0-9_]*\\)" . (1 font-lock-type-face))
   ;; Function declarations (with or without parentheses)
   '("\\bfnc\\s-+\\([a-zA-Z_][a-zA-Z0-9_]*\\)" 1 font-lock-function-name-face)
   ;; Method calls (with or without parentheses)
   '("\\.\\([a-zA-Z_][a-zA-Z0-9_]*\\)\\s-*(" 1 font-lock-function-name-face)
    '("\\.\\([a-zA-Z_][a-zA-Z0-9_]*\\)\\s-*[;:{]" 1 font-lock-function-name-face)
    ;; String interpolation: highlight the { } delimiters, but ONLY
    ;; inside one double-quoted string. Both ends are anchored by a quote
    ;; and the middle cannot cross one, so a match can never leak into
    ;; single-quoted char literals such as '{' or '}'.
    '("\"[^\"]*?\\({\\)[^{}]*\\(}\\)[^\"]*?\"" (1 font-lock-variable-name-face t) (2 font-lock-variable-name-face t))
    ;; Char literals ('x', '\n', '{'): single-quoted text is a CHARACTER,
    ;; not a string — its own face, and never string-interpolated.
    '("'\\(\\\\.\\|[^'\\\\]\\)'" (0 font-lock-constant-face t))
    )
  "Default font-lock keywords for Leash mode")

(defvar leash-syntax-table
  (let ((st (make-syntax-table)))
    ;; Comments: // single-line and /*...*/ multi-line
    (modify-syntax-entry ?/ ". 124b" st)
    (modify-syntax-entry ?* ". 23" st)
    (modify-syntax-entry ?\n "> b" st)
    ;; Strings: "..." and """..."""
    (modify-syntax-entry ?\" "\"" st)
    (modify-syntax-entry ?' "\"" st)
    (modify-syntax-entry ?\\ "\\" st)
    st)
  "Syntax table for leash-mode")

;;;###autoload
(define-derived-mode leash-mode prog-mode "Leash"
  "Major mode for editing Leash source files."
  :syntax-table leash-syntax-table
  (setq-local comment-start "// ")
  (setq-local comment-end "")
  (setq-local comment-start-skip "//+\\s-*")
  (setq-local indent-tabs-mode nil)
  (setq-local tab-width 4)
  (setq font-lock-defaults '((leash-font-lock-keywords))))

(provide 'leash-mode)

;;; leash-mode.el ends here
