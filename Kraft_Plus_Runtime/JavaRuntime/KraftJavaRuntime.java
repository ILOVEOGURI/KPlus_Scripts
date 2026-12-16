import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class KraftJavaRuntime {
    private static final ThreadLocal<StringBuilder> PARALLEL_OUTPUT = new ThreadLocal<>();

    private static final class KraftError extends RuntimeException {
        private static final long serialVersionUID = 1L;
        KraftError(String message) { super(message); }
    }

    private static final class Token {
        final String type;
        final Object value;
        final int position;
        Token(String type, Object value, int position) {
            this.type = type;
            this.value = value;
            this.position = position;
        }
    }

    private static final class Lexer {
        private final String source;
        private final List<Token> tokens = new ArrayList<>();
        private int index;

        Lexer(String source) { this.source = source; }

        List<Token> tokenize() {
            while (index < source.length()) {
                char ch = source.charAt(index);
                if (ch == ' ' || ch == '\t' || ch == '\r') { index++; continue; }
                if (ch == '\n') { tokens.add(new Token("NEWLINE", "\n", index++)); continue; }
                if (ch == '#' || starts("//") || starts("--")) { skipLine(); continue; }
                if (starts("/*")) { skipBlock(); continue; }
                if (ch == '"' ) { readString(); continue; }
                if (Character.isDigit(ch)) { readNumber(); continue; }
                if (Character.isLetter(ch) || ch == '_') { readIdentifier(); continue; }
                if ("{}()[];,. :".indexOf(ch) >= 0 && ch != ' ') {
                    tokens.add(new Token(punctuation(ch), String.valueOf(ch), index++));
                    continue;
                }
                if ("+-*/%<>=!&|".indexOf(ch) >= 0) { readOperator(); continue; }
                throw error("Unexpected character " + quote(ch), index);
            }
            tokens.add(new Token("EOF", null, index));
            return tokens;
        }

        private boolean starts(String value) { return source.startsWith(value, index); }
        private void skipLine() {
            while (index < source.length() && source.charAt(index) != '\n') index++;
        }
        private void skipBlock() {
            int start = index;
            index += 2;
            while (index < source.length() && !starts("*/")) index++;
            if (index >= source.length()) throw error("Unterminated block comment", start);
            index += 2;
        }
        private String punctuation(char ch) {
            switch (ch) {
                case '{': return "LBRACE"; case '}': return "RBRACE";
                case '(': return "LPAREN"; case ')': return "RPAREN";
                case '[': return "LBRACKET"; case ']': return "RBRACKET";
                case ';': return "SEMI"; case ',': return "COMMA";
                case '.': return "DOT"; case ':': return "COLON";
                default: throw new IllegalStateException();
            }
        }
        private void readString() {
            int start = index++;
            StringBuilder result = new StringBuilder();
            while (index < source.length()) {
                char ch = source.charAt(index++);
                if (ch == '"') {
                    tokens.add(new Token("STRING", result.toString(), start));
                    return;
                }
                if (ch == '\\') {
                    if (index >= source.length()) break;
                    char escaped = source.charAt(index++);
                    switch (escaped) {
                        case 'n': result.append('\n'); break;
                        case 't': result.append('\t'); break;
                        case '\\': result.append('\\'); break;
                        case '"': result.append('"'); break;
                        default: result.append(escaped);
                    }
                } else result.append(ch);
            }
            throw error("Unterminated string literal", start);
        }
        private void readNumber() {
            int start = index;
            while (index < source.length() && Character.isDigit(source.charAt(index))) index++;
            boolean decimal = index < source.length() && source.charAt(index) == '.';
            if (decimal) {
                index++;
                while (index < source.length() && Character.isDigit(source.charAt(index))) index++;
            }
            String value = source.substring(start, index);
            tokens.add(new Token("NUMBER", decimal ? Double.valueOf(value) : new BigInteger(value), start));
        }
        private void readIdentifier() {
            int start = index++;
            while (index < source.length()) {
                char ch = source.charAt(index);
                if (!Character.isLetterOrDigit(ch) && ch != '_') break;
                index++;
            }
            String value = source.substring(start, index);
            String type = value;
            if (type.equals("var")) type = "let";
            if (type.equals("true")) type = "TRUE";
            else if (type.equals("false")) type = "FALSE";
            else if (type.equals("let")) type = "LET";
            else if (type.equals("func")) type = "FUNC";
            else if (type.equals("class")) type = "CLASS";
            else if (type.equals("if")) type = "IF";
            else if (type.equals("elif")) type = "ELIF";
            else if (type.equals("else")) type = "ELSE";
            else if (type.equals("while")) type = "WHILE";
            else if (type.equals("for")) type = "FOR";
            else if (type.equals("in")) type = "IN";
            else if (type.equals("break")) type = "BREAK";
            else if (type.equals("continue")) type = "CONTINUE";
            else if (type.equals("return")) type = "RETURN";
            else if (type.equals("print")) type = "PRINT";
            else if (type.equals("say")) type = "SAY";
            else if (type.equals("ask")) type = "ASK";
            else if (type.equals("new")) type = "NEW";
            else if (type.equals("and")) type = "AND";
            else if (type.equals("or")) type = "OR";
            else if (type.equals("not")) type = "NOT";
            else if (type.equals("parallel")) type = "PARALLEL";
            else if (type.equals("task")) type = "TASK";
            else if (isType(value)) type = "TYPE";
            else type = "IDENT";
            tokens.add(new Token(type, value, start));
        }
        private boolean isType(String name) {
            return List.of("Int", "int", "i32", "i64", "u32", "u64", "usize",
                    "char", "rune", "byte", "short", "long", "size_t", "auto",
                    "Float", "float", "f32", "f64", "double", "decimal",
                    "String", "string", "str", "Bool", "bool", "Void", "void").contains(name);
        }
        private void readOperator() {
            int start = index;
            String[] operators = {":=", "->", "+=", "-=", "*=", "/=", "%=", "==", "!=", "<=", ">=", "&&", "||"};
            for (String operator : operators) {
                if (starts(operator)) {
                    index += operator.length();
                    String type;
                    switch (operator) {
                        case ":=": type = "SHORT_ASSIGN"; break;
                        case "->": type = "ARROW"; break;
                        case "+=": type = "PLUS_ASSIGN"; break;
                        case "-=": type = "MINUS_ASSIGN"; break;
                        case "*=": type = "STAR_ASSIGN"; break;
                        case "/=": type = "SLASH_ASSIGN"; break;
                        case "%=": type = "MOD_ASSIGN"; break;
                        case "==": type = "EQ"; break;
                        case "!=": type = "NE"; break;
                        case "<=": type = "LE"; break;
                        case ">=": type = "GE"; break;
                        case "&&": type = "AND"; break;
                        default: type = "OR";
                    }
                    tokens.add(new Token(type, operator, start));
                    return;
                }
            }
            char ch = source.charAt(index++);
            String type;
            switch (ch) {
                case '=': type = "ASSIGN"; break; case '+': type = "PLUS"; break;
                case '-': type = "MINUS"; break; case '*': type = "STAR"; break;
                case '/': type = "SLASH"; break; case '%': type = "MOD"; break;
                case '<': type = "LT"; break; case '>': type = "GT"; break;
                case '!': type = "NOT"; break; case '&': type = "AND"; break;
                case '|': type = "OR"; break;
                default: throw error("Unsupported operator " + quote(ch), start);
            }
            tokens.add(new Token(type, String.valueOf(ch), start));
        }
    }

    private interface Expr {}
    private interface Stmt {}
    private static final class Literal implements Expr { final Object value; Literal(Object v) { value = v; } }
    private static final class Variable implements Expr { final String name; Variable(String n) { name = n; } }
    private static final class Binary implements Expr {
        final Expr left; final String op; final Expr right;
        Binary(Expr l, String o, Expr r) { left = l; op = o; right = r; }
    }
    private static final class Unary implements Expr {
        final String op; final Expr value; Unary(String o, Expr v) { op = o; value = v; }
    }
    private static final class Call implements Expr {
        final Expr callee; final List<Expr> args; Call(Expr c, List<Expr> a) { callee = c; args = a; }
    }
    private static final class Member implements Expr {
        final Expr object; final String name; Member(Expr o, String n) { object = o; name = n; }
    }
    private static final class Index implements Expr {
        final Expr object; final Expr index; Index(Expr o, Expr i) { object = o; index = i; }
    }
    private static final class NewValue implements Expr {
        final String className; final List<Expr> args;
        NewValue(String n, List<Expr> a) { className = n; args = a; }
    }
    private static final class ListValue implements Expr { final List<Expr> values; ListValue(List<Expr> v) { values = v; } }
    private static final class MapValue implements Expr {
        final List<Expr> keys, values; MapValue(List<Expr> k, List<Expr> v) { keys = k; values = v; }
    }
    private static final class ParallelValue implements Expr {
        final List<Call> tasks; ParallelValue(List<Call> tasks) { this.tasks = tasks; }
    }
    private static final class Declare implements Stmt {
        final String name; final Expr value; Declare(String n, Expr v) { name = n; value = v; }
    }
    private static final class Assign implements Stmt {
        final Expr target, value; final String operator;
        Assign(Expr t, Expr v, String o) { target = t; value = v; operator = o; }
    }
    private static final class Output implements Stmt { final List<Expr> values; Output(List<Expr> v) { values = v; } }
    private static final class Return implements Stmt { final Expr value; Return(Expr v) { value = v; } }
    private static final class Block implements Stmt { final List<Stmt> statements; Block(List<Stmt> s) { statements = s; } }
    private static final class If implements Stmt {
        final Expr condition; final Block yes, no;
        If(Expr c, Block y, Block n) { condition = c; yes = y; no = n; }
    }
    private static final class While implements Stmt {
        final Expr condition; final Block body; While(Expr c, Block b) { condition = c; body = b; }
    }
    private static final class For implements Stmt {
        final String name; final Expr iterable; final Block body;
        For(String n, Expr i, Block b) { name = n; iterable = i; body = b; }
    }
    private static final class Break implements Stmt {}
    private static final class Continue implements Stmt {}
    private static final class Parameter { final String name; Parameter(String n) { name = n; } }
    private static final class Function implements Stmt {
        final String name; final List<Parameter> params; final Block body;
        Function(String n, List<Parameter> p, Block b) { name = n; params = p; body = b; }
    }
    private static final class Field implements Stmt {
        final String name; final Expr value; Field(String n, Expr v) { name = n; value = v; }
    }
    private static final class ClassDeclaration implements Stmt {
        final String name; final List<Stmt> members;
        ClassDeclaration(String n, List<Stmt> m) { name = n; members = m; }
    }

    private static final class Parser {
        private final List<Token> tokens;
        private int index;
        Parser(List<Token> tokens) { this.tokens = tokens; }
        List<Stmt> parse() {
            List<Stmt> statements = new ArrayList<>();
            while (!check("EOF")) {
                if (match("NEWLINE")) continue;
                statements.add(statement());
            }
            return statements;
        }
        private Stmt statement() {
            if (match("LET")) {
                if (check("IDENT") && peek().value.equals("mut")) advance();
                String name = expect("IDENT").value.toString();
                if (match("COLON")) expect("TYPE");
                expect("ASSIGN");
                Expr value = expression();
                optionalSemi();
                return new Declare(name, value);
            }
            if (check("IDENT") && peekNext().type.equals("SHORT_ASSIGN")) {
                String name = advance().value.toString(); advance();
                Expr value = expression(); optionalSemi();
                return new Declare(name, value);
            }
            if (match("PRINT")) {
                expect("LPAREN");
                return output(true);
            }
            if (match("SAY")) return output(match("LPAREN"));
            if (match("BREAK")) { optionalSemi(); return new Break(); }
            if (match("CONTINUE")) { optionalSemi(); return new Continue(); }
            if (match("RETURN")) {
                Expr value = check("NEWLINE") || check("SEMI") || check("RBRACE") || check("EOF") ? null : expression();
                optionalSemi();
                return new Return(value);
            }
            if (match("IF")) return ifStatement();
            if (match("WHILE")) { Expr c = expression(); return new While(c, block()); }
            if (match("FOR")) {
                String name = expect("IDENT").value.toString(); expect("IN");
                return new For(name, expression(), block());
            }
            if (match("FUNC")) return function();
            if (match("CLASS")) return classDeclaration();
            Expr target = expression();
            String op = assignmentOperator();
            if (op != null) {
                Expr value = expression(); optionalSemi();
                if (!(target instanceof Variable || target instanceof Member || target instanceof Index))
                    throw error("Only variables, class fields, and list or map items can be assigned.", previous().position);
                return new Assign(target, value, op);
            }
            optionalSemi();
            return new ExprStatement(target);
        }
        private Stmt ifStatement() {
            Expr condition = expression();
            Block yes = block();
            while (match("NEWLINE")) {}
            Block no = null;
            if (match("ELIF")) no = new Block(List.of(ifStatement()));
            else if (match("ELSE")) no = match("IF") ? new Block(List.of(ifStatement())) : block();
            return new If(condition, yes, no);
        }
        private Function function() {
            String name = expect("IDENT").value.toString(); expect("LPAREN");
            List<Parameter> params = new ArrayList<>();
            if (!check("RPAREN")) {
                do {
                    params.add(new Parameter(expect("IDENT").value.toString()));
                    expect("COLON"); expect("TYPE");
                } while (match("COMMA"));
            }
            expect("RPAREN");
            if (match("ARROW")) expect("TYPE");
            return new Function(name, params, block());
        }
        private Stmt classDeclaration() {
            String name = expect("IDENT").value.toString();
            expect("LBRACE");
            List<Stmt> members = new ArrayList<>();
            while (!check("RBRACE") && !check("EOF")) {
                if (match("NEWLINE")) continue;
                if (match("FUNC")) { members.add(function()); continue; }
                String field = expect("IDENT").value.toString();
                expect("COLON"); expect("TYPE");
                Expr value = match("ASSIGN") ? expression() : null;
                optionalSemi();
                members.add(new Field(field, value));
            }
            expect("RBRACE");
            return new ClassDeclaration(name, members);
        }
        private Block block() {
            expect("LBRACE");
            List<Stmt> statements = new ArrayList<>();
            while (!check("RBRACE") && !check("EOF")) {
                if (match("NEWLINE")) continue;
                statements.add(statement());
            }
            expect("RBRACE");
            return new Block(statements);
        }
        private Output output(boolean parenthesized) {
            List<Expr> values = new ArrayList<>();
            if (!parenthesized || !check("RPAREN")) {
                do { values.add(expression()); } while (match("COMMA"));
            }
            if (parenthesized) expect("RPAREN");
            optionalSemi();
            return new Output(values);
        }
        private String assignmentOperator() {
            if (match("ASSIGN")) return "=";
            if (match("PLUS_ASSIGN")) return "+";
            if (match("MINUS_ASSIGN")) return "-";
            if (match("STAR_ASSIGN")) return "*";
            if (match("SLASH_ASSIGN")) return "/";
            if (match("MOD_ASSIGN")) return "%";
            return null;
        }
        private Expr expression() { return or(); }
        private Expr or() {
            Expr e = and();
            while (match("OR")) e = new Binary(e, "or", and());
            return e;
        }
        private Expr and() {
            Expr e = equality();
            while (match("AND")) e = new Binary(e, "and", equality());
            return e;
        }
        private Expr equality() {
            Expr e = comparison();
            while (true) {
                if (match("EQ")) e = new Binary(e, "==", comparison());
                else if (match("NE")) e = new Binary(e, "!=", comparison());
                else return e;
            }
        }
        private Expr comparison() {
            Expr e = additive();
            while (true) {
                if (match("LT")) e = new Binary(e, "<", additive());
                else if (match("GT")) e = new Binary(e, ">", additive());
                else if (match("LE")) e = new Binary(e, "<=", additive());
                else if (match("GE")) e = new Binary(e, ">=", additive());
                else if (match("IN")) e = new Binary(e, "in", additive());
                else return e;
            }
        }
        private Expr additive() {
            Expr e = multiplicative();
            while (true) {
                if (match("PLUS")) e = new Binary(e, "+", multiplicative());
                else if (match("MINUS")) e = new Binary(e, "-", multiplicative());
                else return e;
            }
        }
        private Expr multiplicative() {
            Expr e = unary();
            while (true) {
                if (match("STAR")) e = new Binary(e, "*", unary());
                else if (match("SLASH")) e = new Binary(e, "/", unary());
                else if (match("MOD")) e = new Binary(e, "%", unary());
                else return e;
            }
        }
        private Expr unary() {
            if (match("NOT")) return new Unary("not", unary());
            if (match("MINUS")) return new Unary("-", unary());
            return postfix();
        }
        private Expr postfix() {
            Expr e = primary();
            while (true) {
                if (match("DOT")) e = new Member(e, expect("IDENT").value.toString());
                else if (match("LBRACKET")) { Expr i = expression(); expect("RBRACKET"); e = new Index(e, i); }
                else if (match("LPAREN")) e = new Call(e, arguments());
                else return e;
            }
        }
        private List<Expr> arguments() {
            List<Expr> args = new ArrayList<>();
            if (!check("RPAREN")) do { args.add(expression()); } while (match("COMMA"));
            expect("RPAREN");
            return args;
        }
        private Expr primary() {
            if (match("NUMBER") || match("STRING")) return new Literal(previous().value);
            if (match("TRUE")) return new Literal(Boolean.TRUE);
            if (match("FALSE")) return new Literal(Boolean.FALSE);
            if (match("IDENT")) return new Variable(previous().value.toString());
            if (match("ASK")) {
                if (match("STRING")) return new Call(new Variable("ask"), List.of(new Literal(previous().value)));
                return new Variable("ask");
            }
            if (match("LBRACKET")) {
                List<Expr> values = new ArrayList<>(); newlines();
                if (!check("RBRACKET")) {
                    do { values.add(expression()); newlines(); } while (match("COMMA") && !check("RBRACKET"));
                }
                expect("RBRACKET"); return new ListValue(values);
            }
            if (match("LBRACE")) {
                List<Expr> keys = new ArrayList<>(), values = new ArrayList<>(); newlines();
                if (!check("RBRACE")) {
                    do {
                        keys.add(expression()); expect("COLON"); values.add(expression()); newlines();
                    } while (match("COMMA") && !check("RBRACE"));
                }
                expect("RBRACE"); return new MapValue(keys, values);
            }
            if (match("NEW")) {
                String name = expect("IDENT").value.toString(); expect("LPAREN");
                return new NewValue(name, arguments());
            }
            if (match("PARALLEL")) {
                expect("LBRACE");
                List<Call> tasks = new ArrayList<>();
                newlines();
                while (!check("RBRACE") && !check("EOF")) {
                    expect("TASK");
                    String function = expect("IDENT").value.toString();
                    expect("LPAREN");
                    tasks.add(new Call(new Variable(function), arguments()));
                    optionalSemi();
                }
                expect("RBRACE");
                return new ParallelValue(tasks);
            }
            if (match("LPAREN")) { Expr e = expression(); expect("RPAREN"); return e; }
            throw error("Unexpected token " + peek().type, peek().position);
        }
        private void newlines() { while (match("NEWLINE")) {} }
        private void optionalSemi() { match("SEMI"); newlines(); }
        private boolean check(String type) { return peek().type.equals(type); }
        private boolean match(String type) { if (!check(type)) return false; advance(); return true; }
        private Token advance() { if (!check("EOF")) index++; return tokens.get(index - 1); }
        private Token expect(String type) {
            if (!check(type)) throw error("Expected " + type + " but found " + peek().type, peek().position);
            return advance();
        }
        private Token peek() { return tokens.get(index); }
        private Token peekNext() { return tokens.get(Math.min(index + 1, tokens.size() - 1)); }
        private Token previous() { return tokens.get(index - 1); }
    }
    private static final class ExprStatement implements Stmt { final Expr expr; ExprStatement(Expr e) { expr = e; } }

    private static final class Environment {
        final Environment parent;
        final Map<String, Object> values = new LinkedHashMap<>();
        Environment(Environment parent) { this.parent = parent; }
        void define(String name, Object value) { values.put(name, value); }
        Object get(String name) {
            if (values.containsKey(name)) return values.get(name);
            if (parent != null) return parent.get(name);
            throw new KraftError("I don't know the variable '" + name + "'. Create it first with let.");
        }
        void assign(String name, Object value) {
            if (values.containsKey(name)) { values.put(name, value); return; }
            if (parent != null) { parent.assign(name, value); return; }
            throw new KraftError("I don't know the variable '" + name + "'. Create it with let before changing it.");
        }
    }

    private interface Invokable { Object invoke(List<Object> args); }
    private static final class ReturnSignal extends RuntimeException {
        private static final long serialVersionUID = 1L;
        final transient Object value; ReturnSignal(Object value) { this.value = value; }
    }
    private static final class BreakSignal extends RuntimeException {
        private static final long serialVersionUID = 1L;
    }
    private static final class ContinueSignal extends RuntimeException {
        private static final long serialVersionUID = 1L;
    }

    private static final class RangeValue implements Iterable<Object> {
        final BigInteger start, stop, step;
        RangeValue(BigInteger start, BigInteger stop, BigInteger step) {
            if (step.signum() == 0) throw new KraftError("range() cannot count by zero.");
            this.start = start; this.stop = stop; this.step = step;
        }
        BigInteger length() {
            if ((step.signum() > 0 && start.compareTo(stop) >= 0)
                    || (step.signum() < 0 && start.compareTo(stop) <= 0)) return BigInteger.ZERO;
            BigInteger distance = step.signum() > 0 ? stop.subtract(start) : start.subtract(stop);
            BigInteger stride = step.abs();
            return distance.add(stride).subtract(BigInteger.ONE).divide(stride);
        }
        Object get(Object key) {
            int i = Interpreter.index(key);
            BigInteger size = length();
            BigInteger position = BigInteger.valueOf(i);
            if (position.signum() < 0) position = size.add(position);
            if (position.signum() < 0 || position.compareTo(size) >= 0)
                throw new KraftError("Index " + i + " is outside the available items.");
            return start.add(step.multiply(position));
        }
        @Override public java.util.Iterator<Object> iterator() {
            return new java.util.Iterator<Object>() {
                BigInteger current = start;
                public boolean hasNext() {
                    return step.signum() > 0 ? current.compareTo(stop) < 0 : current.compareTo(stop) > 0;
                }
                public Object next() {
                    if (!hasNext()) throw new java.util.NoSuchElementException();
                    BigInteger value = current; current = current.add(step); return value;
                }
            };
        }
    }

    private static final class UserFunction implements Invokable {
        final String name;
        final List<Parameter> params;
        final Block body;
        final Environment closure;
        final Interpreter interpreter;
        final Instance receiver;
        UserFunction(String name, List<Parameter> params, Block body, Environment closure,
                     Interpreter interpreter, Instance receiver) {
            this.name = name; this.params = params; this.body = body; this.closure = closure;
            this.interpreter = interpreter; this.receiver = receiver;
        }
        UserFunction bind(Instance instance) {
            return new UserFunction(name, params, body, closure, interpreter, instance);
        }
        @Override public Object invoke(List<Object> args) {
            if (args.size() != params.size())
                throw new KraftError("Function '" + name + "' needs " + params.size()
                        + " argument(s), but got " + args.size() + ".");
            Environment local = new Environment(closure);
            if (receiver != null) {
                local.define("self", receiver); local.define("this", receiver);
                for (Map.Entry<String, Object> field : receiver.fields.entrySet())
                    local.define(field.getKey(), field.getValue());
            }
            for (int i = 0; i < args.size(); i++) local.define(params.get(i).name, args.get(i));
            try { interpreter.executeBlock(body, local); }
            catch (ReturnSignal result) { return result.value; }
            catch (BreakSignal | ContinueSignal signal) {
                throw new KraftError("break and continue can only be used inside a loop in the same function.");
            }
            return null;
        }
    }
    private static final class KraftClass {
        final String name;
        final Environment closure;
        final Map<String, Field> fields = new LinkedHashMap<>();
        final Map<String, UserFunction> methods = new LinkedHashMap<>();
        final Interpreter interpreter;
        KraftClass(ClassDeclaration declaration, Environment closure, Interpreter interpreter) {
            this.name = declaration.name; this.closure = closure; this.interpreter = interpreter;
            for (Stmt member : declaration.members) {
                if (member instanceof Field) {
                    Field field = (Field) member; fields.put(field.name, field);
                } else if (member instanceof Function) {
                    Function function = (Function) member;
                    methods.put(function.name, new UserFunction(function.name, function.params,
                            function.body, closure, interpreter, null));
                }
            }
        }
        Instance create(List<Object> args) {
            Instance instance = new Instance(this);
            Environment fieldEnv = new Environment(closure);
            fieldEnv.define("self", instance); fieldEnv.define("this", instance);
            for (Field field : fields.values()) {
                Object value = field.value == null ? null : interpreter.evaluate(field.value, fieldEnv);
                instance.fields.put(field.name, value);
                fieldEnv.define(field.name, value);
            }
            UserFunction init = methods.get("init");
            if (init != null) init.bind(instance).invoke(args);
            else if (!args.isEmpty())
                throw new KraftError("Class '" + name + "' has no init method and does not take arguments.");
            return instance;
        }
    }
    private static final class Instance {
        final KraftClass type;
        final Map<String, Object> fields = new LinkedHashMap<>();
        Instance(KraftClass type) { this.type = type; }
    }
    private static final class Namespace {
        final String name;
        Namespace(String name) { this.name = name; }
    }
    private static final class TaskResult {
        final Object value;
        final String output;
        TaskResult(Object value, String output) { this.value = value; this.output = output; }
    }

    private static final class Interpreter {
        final Environment globals = new Environment(null);
        final BufferedReader input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        final Random random = new Random();
        final boolean parallelWorker;
        List<Stmt> program = List.of();
        Interpreter() { this(false); }
        Interpreter(boolean parallelWorker) {
            this.parallelWorker = parallelWorker;
            registerBuiltins();
        }

        private void builtin(String name, Invokable function) { globals.define(name, function); }
        private void registerBuiltins() {
            builtin("print", args -> { printValues(args); return null; });
            builtin("say", args -> { printValues(args); return null; });
            builtin("ask", args -> {
                if (parallelWorker) throw new KraftError("ask() cannot be used inside a parallel task.");
                if (args.size() > 1 || (!args.isEmpty() && !(args.get(0) instanceof String)))
                    throw new KraftError("ask() takes at most one text prompt.");
                if (!args.isEmpty()) { System.out.print(args.get(0)); System.out.flush(); }
                try { return input.readLine(); }
                catch (java.io.IOException error) { throw new KraftError("Could not read console input: " + error.getMessage()); }
            });
            builtin("scan", args -> globals.get("ask") instanceof Invokable
                    ? ((Invokable) globals.get("ask")).invoke(args) : null);
            builtin("len", args -> {
                requireCount("len", args, 1);
                Object value = args.get(0);
                if (value instanceof String) return BigInteger.valueOf(((String) value).codePointCount(0, ((String) value).length()));
                if (value instanceof List<?>) return BigInteger.valueOf(((List<?>) value).size());
                if (value instanceof Map<?, ?>) return BigInteger.valueOf(((Map<?, ?>) value).size());
                if (value instanceof RangeValue) return ((RangeValue) value).length();
                throw new KraftError("len() works with text, lists, maps, and ranges.");
            });
            builtin("range", args -> {
                if (args.size() < 1 || args.size() > 3) throw new KraftError("range() needs one, two, or three whole-number arguments.");
                List<BigInteger> values = new ArrayList<>();
                for (Object arg : args) {
                    if (!(arg instanceof BigInteger)) throw new KraftError("range() needs whole-number arguments.");
                    values.add((BigInteger) arg);
                }
                if (values.size() == 1) return new RangeValue(BigInteger.ZERO, values.get(0), BigInteger.ONE);
                return new RangeValue(values.get(0), values.get(1), values.size() == 3 ? values.get(2) : BigInteger.ONE);
            });
            builtin("toInt", args -> {
                requireCount("toInt", args, 1);
                try {
                    Object value = args.get(0);
                    if (value instanceof BigInteger) return value;
                    if (value instanceof Boolean) return (Boolean) value ? BigInteger.ONE : BigInteger.ZERO;
                    if (value instanceof Number) return BigDecimal.valueOf(((Number) value).doubleValue()).toBigInteger();
                    return new BigInteger(value.toString().trim());
                } catch (RuntimeException error) { throw new KraftError("toInt() needs text or a number that can become a whole number."); }
            });
            builtin("toFloat", args -> {
                requireCount("toFloat", args, 1);
                if (args.get(0) instanceof Boolean) return (Boolean) args.get(0) ? 1.0 : 0.0;
                try { return Double.valueOf(args.get(0).toString()); }
                catch (RuntimeException error) { throw new KraftError("toFloat() needs text or a number."); }
            });
            builtin("toText", args -> { requireCount("toText", args, 1); return display(args.get(0)); });
            builtin("abs", args -> { requireCount("abs", args, 1); requireNumericOperand(args.get(0), "abs"); return absolute(args.get(0)); });
            builtin("min", args -> minMax(args, true));
            builtin("max", args -> minMax(args, false));
            builtin("round", args -> {
                if (args.size() < 1 || args.size() > 2) throw new KraftError("round(number) or round(number, decimalPlaces) needs a number.");
                requireNumericOperand(args.get(0), "round");
                int places = args.size() == 2 ? index(args.get(1)) : 0;
                double result = BigDecimal.valueOf(number(args.get(0))).setScale(places, RoundingMode.HALF_EVEN).doubleValue();
                if (args.size() == 2) return result;
                return BigDecimal.valueOf(result).toBigInteger();
            });
            builtin("randomInt", args -> {
                requireCount("randomInt", args, 2);
                if (!(args.get(0) instanceof BigInteger) || !(args.get(1) instanceof BigInteger))
                    throw new KraftError("randomInt(low, high) needs two whole numbers.");
                BigInteger low = (BigInteger) args.get(0), high = (BigInteger) args.get(1);
                if (low.compareTo(high) > 0) throw new KraftError("randomInt() needs low to be less than or equal to high.");
                BigInteger width = high.subtract(low).add(BigInteger.ONE);
                BigInteger offset;
                do { offset = new BigInteger(width.bitLength(), random); } while (offset.compareTo(width) >= 0);
                return low.add(offset);
            });
            builtin("randomChoice", args -> {
                requireCount("randomChoice", args, 1);
                if (!(args.get(0) instanceof List<?>) || ((List<?>) args.get(0)).isEmpty())
                    throw new KraftError("randomChoice(list) needs a non-empty list.");
                List<?> list = (List<?>) args.get(0); return list.get(random.nextInt(list.size()));
            });
            builtin("sum", args -> {
                requireCount("sum", args, 1);
                if (!(args.get(0) instanceof List<?>)) throw new KraftError("sum(list) needs one list of numbers.");
                Object total = BigInteger.ZERO;
                for (Object item : (List<?>) args.get(0)) {
                    requireNumber(item, "sum");
                    total = addNumbers(total, item);
                }
                return total;
            });
            builtin("sorted", args -> {
                requireCount("sorted", args, 1);
                List<Object> items = new ArrayList<>();
                Object value = args.get(0);
                if (value instanceof List<?>) items.addAll((List<?>) value);
                else if (value instanceof String) ((String) value).codePoints().forEach(cp -> items.add(new String(Character.toChars(cp))));
                else throw new KraftError("sorted(listOrText) needs one list or text value.");
                try { items.sort(Interpreter::compare); }
                catch (RuntimeException error) { throw new KraftError("The list items must be the same kind of sortable value."); }
                return items;
            });
            builtin("contains", args -> {
                requireCount("contains", args, 2); Object collection = args.get(0);
                if (collection instanceof List<?>) return ((List<?>) collection).contains(args.get(1));
                if (collection instanceof Map<?, ?>) {
                    requireMapKey(args.get(1));
                    return ((Map<?, ?>) collection).containsKey(args.get(1));
                }
                if (collection instanceof String) return ((String) collection).contains(args.get(1).toString());
                throw new KraftError("contains(listOrMapOrText, value) needs a collection and a value.");
            });
            builtin("keys", args -> { requireCount("keys", args, 1); if (!(args.get(0) instanceof Map<?, ?>)) throw new KraftError("keys(map) needs one map."); return new ArrayList<>(((Map<?, ?>) args.get(0)).keySet()); });
            builtin("values", args -> { requireCount("values", args, 1); if (!(args.get(0) instanceof Map<?, ?>)) throw new KraftError("values(map) needs one map."); return new ArrayList<>(((Map<?, ?>) args.get(0)).values()); });
            builtin("join", args -> {
                requireCount("join", args, 2);
                if (!(args.get(0) instanceof List<?>) || !(args.get(1) instanceof String)) throw new KraftError("join(listOfText, separator) needs a list of text and a text separator.");
                List<String> parts = new ArrayList<>();
                for (Object item : (List<?>) args.get(0)) {
                    if (!(item instanceof String)) throw new KraftError("Every join item must be text.");
                    parts.add((String) item);
                }
                return String.join((String) args.get(1), parts);
            });
            builtin("split", args -> {
                if (args.size() < 1 || args.size() > 2 || !(args.get(0) instanceof String)) throw new KraftError("split(text, separator) needs text and an optional text separator.");
                String text = (String) args.get(0);
                if (args.size() == 1) {
                    String trimmed = text.trim();
                    return trimmed.isEmpty() ? new ArrayList<>() : new ArrayList<>(List.of(trimmed.split("\\s+")));
                }
                if (!(args.get(1) instanceof String) || ((String) args.get(1)).isEmpty()) throw new KraftError("split() separator must be non-empty text.");
                return new ArrayList<>(List.of(text.split(java.util.regex.Pattern.quote((String) args.get(1)), -1)));
            });
            builtin("upper", args -> textFunction(args, "upper"));
            builtin("lower", args -> textFunction(args, "lower"));
            builtin("trim", args -> textFunction(args, "trim"));
            builtin("replace", args -> {
                requireCount("replace", args, 3);
                if (!(args.get(0) instanceof String) || !(args.get(1) instanceof String) || !(args.get(2) instanceof String))
                    throw new KraftError("replace(text, old, new) needs text values.");
                return ((String) args.get(0)).replace((String) args.get(1), (String) args.get(2));
            });
            builtin("sqrt", args -> { requireCount("sqrt", args, 1); requireNumber(args.get(0), "sqrt"); if (number(args.get(0)) < 0) throw new KraftError("sqrt() cannot use a negative number."); return Math.sqrt(number(args.get(0))); });
            builtin("sin", args -> mathFunction(args, "sin", Math::sin));
            builtin("cos", args -> mathFunction(args, "cos", Math::cos));
            builtin("floor", args -> integralMath(args, "floor", RoundingMode.FLOOR));
            builtin("ceil", args -> integralMath(args, "ceil", RoundingMode.CEILING));
            globals.define("PI", Math.PI);
            globals.define("Console", new Namespace("Console"));
            globals.define("fmt", new Namespace("fmt"));
            for (String ui : List.of("uiWindow", "uiLabel", "uiSetText", "uiButton", "uiRun", "uiChooseVideo", "playVideo",
                    "gameWindow", "gameLoop", "gameClear", "gameRect", "gameCircle", "gameText", "gameKeyDown",
                    "gameMouseDown", "gameMouseX", "gameMouseY", "gameDelta", "gameQuit")) {
                builtin(ui, args -> { throw new KraftError(ui + "() is only available in the Python runtime."); });
            }
        }

        private Object textFunction(List<Object> args, String operation) {
            requireCount(operation, args, 1);
            if (!(args.get(0) instanceof String)) throw new KraftError(operation + "() needs text.");
            String value = (String) args.get(0);
            if (operation.equals("upper")) return value.toUpperCase(java.util.Locale.ROOT);
            if (operation.equals("lower")) return value.toLowerCase(java.util.Locale.ROOT);
            return value.trim();
        }
        private Object mathFunction(List<Object> args, String name, java.util.function.DoubleUnaryOperator function) {
            requireCount(name, args, 1); requireNumber(args.get(0), name);
            return function.applyAsDouble(number(args.get(0)));
        }
        private Object integralMath(List<Object> args, String name, RoundingMode mode) {
            requireCount(name, args, 1);
            requireNumber(args.get(0), name);
            if (args.get(0) instanceof BigInteger) return args.get(0);
            try { return BigDecimal.valueOf(number(args.get(0))).setScale(0, mode).toBigInteger(); }
            catch (NumberFormatException error) { throw new KraftError(name + "() could not calculate that value."); }
        }
        private Object minMax(List<Object> args, boolean minimum) {
            if (args.isEmpty()) throw new KraftError((minimum ? "min" : "max") + "() needs at least one value.");
            List<?> values;
            if (args.size() == 1 && (args.get(0) instanceof List<?> || args.get(0) instanceof RangeValue)) {
                Object value = args.get(0);
                if (value instanceof List<?>) values = (List<?>) value;
                else {
                    List<Object> rangeItems = new ArrayList<>(); for (Object item : (RangeValue) value) rangeItems.add(item); values = rangeItems;
                }
            } else values = args;
            if (values.isEmpty()) throw new KraftError("min() and max() cannot choose from an empty collection.");
            Object best = values.get(0);
            for (int i = 1; i < values.size(); i++) {
                int result = compare(values.get(i), best);
                if (minimum ? result < 0 : result > 0) best = values.get(i);
            }
            return best;
        }
        private static void requireCount(String name, List<Object> args, int count) {
            if (args.size() != count) throw new KraftError(name + "() needs exactly " + count + " argument(s).");
        }
        private static void requireNumber(Object value, String name) {
            if (!(value instanceof BigInteger) && !(value instanceof Number) || value instanceof Boolean)
                throw new KraftError(name + "() needs a number.");
        }
        private static void requireNumericOperand(Object value, String name) {
            if (!isNumericOperand(value)) throw new KraftError(name + "() needs a number.");
        }
        private static boolean isNumericOperand(Object value) { return isNumber(value) || value instanceof Boolean; }
        private static double number(Object value) {
            if (value instanceof Boolean) return (Boolean) value ? 1.0 : 0.0;
            return value instanceof BigInteger ? ((BigInteger) value).doubleValue() : ((Number) value).doubleValue();
        }
        private static Object absolute(Object value) {
            if (value instanceof Boolean) return (Boolean) value ? BigInteger.ONE : BigInteger.ZERO;
            return value instanceof BigInteger ? ((BigInteger) value).abs() : Math.abs(number(value));
        }
        private static Object addNumbers(Object left, Object right) {
            if (left instanceof BigInteger && right instanceof BigInteger) return ((BigInteger) left).add((BigInteger) right);
            return number(left) + number(right);
        }
        private static int compare(Object left, Object right) {
            if (isNumericOperand(left) && isNumericOperand(right)) return decimal(left).compareTo(decimal(right));
            if (left instanceof String && right instanceof String) return ((String) left).compareTo((String) right);
            throw new KraftError("These values cannot be compared.");
        }
        private static boolean isNumber(Object value) { return (value instanceof BigInteger || value instanceof Number) && !(value instanceof Boolean); }
        private static BigDecimal decimal(Object value) {
            if (value instanceof Boolean) return (Boolean) value ? BigDecimal.ONE : BigDecimal.ZERO;
            return value instanceof BigInteger ? new BigDecimal((BigInteger) value) : BigDecimal.valueOf(((Number) value).doubleValue());
        }
        private static Object arithmetic(String operator, Object left, Object right) {
            if (operator.equals("+") && left instanceof String && right instanceof String)
                return (String) left + (String) right;
            if (!isNumericOperand(left) || !isNumericOperand(right))
                throw new KraftError("These values cannot be used with '" + operator + "'.");
            if (operator.equals("/")) {
                if (number(right) == 0.0) throw new KraftError("You cannot divide by zero.");
                return number(left) / number(right);
            }
            if ((left instanceof BigInteger || left instanceof Boolean)
                    && (right instanceof BigInteger || right instanceof Boolean)) {
                BigInteger a = integer(left), b = integer(right);
                switch (operator) {
                    case "+": return a.add(b);
                    case "-": return a.subtract(b);
                    case "*": return a.multiply(b);
                    case "%":
                        if (b.signum() == 0) throw new KraftError("You cannot divide by zero.");
                        return a.remainder(b).add(a.remainder(b).signum() != 0 && a.remainder(b).signum() != b.signum() ? b : BigInteger.ZERO);
                    default: break;
                }
            }
            double a = number(left), b = number(right);
            switch (operator) {
                case "+": return a + b; case "-": return a - b; case "*": return a * b;
                case "%": if (b == 0.0) throw new KraftError("You cannot divide by zero."); return ((a % b) + b) % b;
                default: throw new KraftError("Unsupported operator: " + operator);
            }
        }

        private Object evaluate(Expr expression, Environment env) {
            if (expression instanceof Literal) return ((Literal) expression).value;
            if (expression instanceof Variable) return env.get(((Variable) expression).name);
            if (expression instanceof Binary) {
                Binary binary = (Binary) expression;
                Object left = evaluate(binary.left, env);
                if (binary.op.equals("and")) return truthy(left) && truthy(evaluate(binary.right, env));
                if (binary.op.equals("or")) return truthy(left) || truthy(evaluate(binary.right, env));
                Object right = evaluate(binary.right, env);
                switch (binary.op) {
                    case "+": case "-": case "*": case "/": case "%": return arithmetic(binary.op, left, right);
                    case "==": return equal(left, right);
                    case "!=": return !equal(left, right);
                    case "<": return compare(left, right) < 0;
                    case ">": return compare(left, right) > 0;
                    case "<=": return compare(left, right) <= 0;
                    case ">=": return compare(left, right) >= 0;
                    case "in":
                        if (right instanceof List<?>) return ((List<?>) right).contains(left);
                        if (right instanceof Map<?, ?>) {
                            requireMapKey(left);
                            return ((Map<?, ?>) right).containsKey(left);
                        }
                        if (right instanceof String && left instanceof String) return ((String) right).contains((String) left);
                        throw new KraftError("The value on the right of 'in' must be a list, map, or text.");
                    default: throw new KraftError("Unsupported operator: " + binary.op);
                }
            }
            if (expression instanceof Unary) {
                Unary unary = (Unary) expression; Object value = evaluate(unary.value, env);
                if (unary.op.equals("not")) return !truthy(value);
                if (!isNumericOperand(value)) throw new KraftError("Unary '-' needs a number.");
                return value instanceof BigInteger || value instanceof Boolean ? integer(value).negate() : -number(value);
            }
            if (expression instanceof Call) {
                Call call = (Call) expression;
                Object callee = evaluate(call.callee, env);
                List<Object> args = new ArrayList<>();
                for (Expr arg : call.args) args.add(evaluate(arg, env));
                if (!(callee instanceof Invokable)) throw new KraftError("Attempted to call a value that is not a function.");
                return ((Invokable) callee).invoke(args);
            }
            if (expression instanceof Member) return getMember(evaluate(((Member) expression).object, env), ((Member) expression).name);
            if (expression instanceof Index) return getIndex(evaluate(((Index) expression).object, env), evaluate(((Index) expression).index, env));
            if (expression instanceof NewValue) {
                NewValue newValue = (NewValue) expression;
                Object type = env.get(newValue.className);
                if (!(type instanceof KraftClass)) throw new KraftError("Unknown class: " + newValue.className);
                List<Object> args = new ArrayList<>();
                for (Expr arg : newValue.args) args.add(evaluate(arg, env));
                return ((KraftClass) type).create(args);
            }
            if (expression instanceof ListValue) {
                List<Object> result = new ArrayList<>();
                for (Expr value : ((ListValue) expression).values) result.add(evaluate(value, env));
                return result;
            }
            if (expression instanceof MapValue) {
                MapValue map = (MapValue) expression;
                Map<Object, Object> result = new LinkedHashMap<>();
                for (int i = 0; i < map.keys.size(); i++) {
                    Object key = evaluate(map.keys.get(i), env);
                    requireMapKey(key);
                    result.put(key, evaluate(map.values.get(i), env));
                }
                return result;
            }
            if (expression instanceof ParallelValue) return executeParallel((ParallelValue) expression, env);
            throw new KraftError("Unsupported expression.");
        }
        private Object getMember(Object object, String name) {
            if (object instanceof Instance) {
                Instance instance = (Instance) object;
                if (instance.fields.containsKey(name)) return instance.fields.get(name);
                UserFunction method = instance.type.methods.get(name);
                if (method != null) return (Invokable) args -> method.bind(instance).invoke(args);
                throw new KraftError("Unknown member: " + name);
            }
            if (object instanceof Namespace) {
                Namespace namespace = (Namespace) object;
                if (namespace.name.equals("Console") && name.equals("WriteLine")
                        || namespace.name.equals("fmt") && name.equals("Println"))
                    return (Invokable) args -> { printValues(args); return null; };
                throw new KraftError("Unknown member: " + name);
            }
            if (object instanceof List<?>) {
                List<Object> list = castList(object);
                switch (name) {
                    case "append": return (Invokable) args -> { requireCount(name, args, 1); list.add(args.get(0)); return null; };
                    case "pop": return (Invokable) args -> {
                        if (args.size() > 1) throw new KraftError("pop() takes at most one index.");
                        if (list.isEmpty()) throw new KraftError("pop() cannot use an empty list.");
                        return list.remove(args.isEmpty() ? list.size() - 1 : normalizedIndex(args.get(0), list.size()));
                    };
                    case "remove": return (Invokable) args -> { requireCount(name, args, 1); if (!list.remove(args.get(0))) throw new KraftError("That value is not in the list."); return null; };
                    case "clear": return (Invokable) args -> { requireCount(name, args, 0); list.clear(); return null; };
                    default: throw new KraftError("This list has no member named '" + name + "'.");
                }
            }
            if (object instanceof Map<?, ?>) {
                Map<Object, Object> map = castMap(object);
                switch (name) {
                    case "get": return (Invokable) args -> {
                        if (args.size() < 1 || args.size() > 2) throw new KraftError("get() needs a key and optional default.");
                        requireMapKey(args.get(0));
                        return map.containsKey(args.get(0)) ? map.get(args.get(0)) : args.size() == 2 ? args.get(1) : null;
                    };
                    case "keys": return (Invokable) args -> { requireCount(name, args, 0); return new ArrayList<>(map.keySet()); };
                    case "values": return (Invokable) args -> { requireCount(name, args, 0); return new ArrayList<>(map.values()); };
                    case "clear": return (Invokable) args -> { requireCount(name, args, 0); map.clear(); return null; };
                    default: throw new KraftError("This map has no member named '" + name + "'.");
                }
            }
            throw new KraftError("This value has no member named '" + name + "'.");
        }
        private Object getIndex(Object object, Object key) {
            if (object instanceof Map<?, ?>) {
                requireMapKey(key);
                Map<?, ?> map = (Map<?, ?>) object;
                if (!map.containsKey(key)) throw new KraftError("This map does not have the key " + display(key) + ".");
                return map.get(key);
            }
            if (object instanceof List<?>) return ((List<?>) object).get(normalizedIndex(key, ((List<?>) object).size()));
            if (object instanceof String) {
                String text = (String) object;
                int cpIndex = normalizedIndex(key, text.codePointCount(0, text.length()));
                int offset = text.offsetByCodePoints(0, cpIndex);
                return new String(Character.toChars(text.codePointAt(offset)));
            }
            if (object instanceof RangeValue) return ((RangeValue) object).get(key);
            throw new KraftError("You can use [index] with a list, map, text, or range.");
        }
        private void setTarget(Expr target, Object value, Environment env) {
            if (target instanceof Variable) { env.assign(((Variable) target).name, value); return; }
            if (target instanceof Member) {
                Member member = (Member) target;
                Object object = evaluate(member.object, env);
                if (!(object instanceof Instance)) throw new KraftError("Only Kraft+ class fields can be changed with dot notation.");
                ((Instance) object).fields.put(member.name, value); return;
            }
            if (target instanceof Index) {
                Index index = (Index) target;
                Object object = evaluate(index.object, env), key = evaluate(index.index, env);
                if (object instanceof Map<?, ?>) { requireMapKey(key); castMap(object).put(key, value); return; }
                if (object instanceof List<?>) { castList(object).set(normalizedIndex(key, ((List<?>) object).size()), value); return; }
                throw new KraftError("You can change an item by index only in a list or map.");
            }
            throw new KraftError("Invalid assignment target.");
        }
        @SuppressWarnings("unchecked")
        private static List<Object> castList(Object value) { return (List<Object>) value; }
        @SuppressWarnings("unchecked")
        private static Map<Object, Object> castMap(Object value) { return (Map<Object, Object>) value; }
        private static int normalizedIndex(Object value, int size) {
            int i = index(value);
            if (i < 0) i += size;
            if (i < 0 || i >= size) throw new KraftError("Index " + value + " is outside the available items.");
            return i;
        }
        private static void requireMapKey(Object key) {
            if (key instanceof List<?> || key instanceof Map<?, ?>)
                throw new KraftError("Map keys must be simple values such as text or numbers.");
        }
        private static int index(Object value) {
            if (!(value instanceof BigInteger)) throw new KraftError("An index must be a whole number.");
            try { return ((BigInteger) value).intValueExact(); }
            catch (ArithmeticException error) { throw new KraftError("Index is outside the available items."); }
        }
        private static boolean equal(Object left, Object right) {
            if (isNumericOperand(left) && isNumericOperand(right)) return decimal(left).compareTo(decimal(right)) == 0;
            return java.util.Objects.equals(left, right);
        }
        private static BigInteger integer(Object value) {
            if (value instanceof Boolean) return (Boolean) value ? BigInteger.ONE : BigInteger.ZERO;
            return (BigInteger) value;
        }
        private static boolean truthy(Object value) {
            if (value == null || Boolean.FALSE.equals(value)) return false;
            if (isNumber(value)) return number(value) != 0.0;
            if (value instanceof String) return !((String) value).isEmpty();
            if (value instanceof List<?>) return !((List<?>) value).isEmpty();
            if (value instanceof Map<?, ?>) return !((Map<?, ?>) value).isEmpty();
            return true;
        }
        private void executeBlock(Block block, Environment env) {
            for (Stmt statement : block.statements) execute(statement, env);
        }
        private void execute(Stmt statement, Environment env) {
            if (statement instanceof Declare) {
                Declare declaration = (Declare) statement;
                env.define(declaration.name, evaluate(declaration.value, env)); return;
            }
            if (statement instanceof Assign) {
                Assign assignment = (Assign) statement;
                Object old = assignment.operator.equals("=") ? null : readTarget(assignment.target, env);
                Object value = evaluate(assignment.value, env);
                if (!assignment.operator.equals("=")) value = arithmetic(assignment.operator, old, value);
                setTarget(assignment.target, value, env); return;
            }
            if (statement instanceof Output) {
                if (parallelWorker && PARALLEL_OUTPUT.get() == null)
                    throw new KraftError("Parallel task output must run inside its worker.");
                List<Object> values = new ArrayList<>();
                for (Expr value : ((Output) statement).values) values.add(evaluate(value, env));
                printValues(values); return;
            }
            if (statement instanceof ExprStatement) { evaluate(((ExprStatement) statement).expr, env); return; }
            if (statement instanceof Return) {
                Return result = (Return) statement; throw new ReturnSignal(result.value == null ? null : evaluate(result.value, env));
            }
            if (statement instanceof If) {
                If branch = (If) statement;
                if (truthy(evaluate(branch.condition, env))) executeBlock(branch.yes, new Environment(env));
                else if (branch.no != null) executeBlock(branch.no, new Environment(env));
                return;
            }
            if (statement instanceof While) {
                While loop = (While) statement;
                while (truthy(evaluate(loop.condition, env))) {
                    try { executeBlock(loop.body, new Environment(env)); }
                    catch (ContinueSignal ignored) { continue; }
                    catch (BreakSignal ignored) { break; }
                }
                return;
            }
            if (statement instanceof For) {
                For loop = (For) statement;
                Object iterable = evaluate(loop.iterable, env);
                Iterable<?> values;
                if (iterable instanceof RangeValue) values = (RangeValue) iterable;
                else if (iterable instanceof List<?>) values = (List<?>) iterable;
                else if (iterable instanceof Map<?, ?>) values = ((Map<?, ?>) iterable).keySet();
                else if (iterable instanceof String) {
                    List<String> chars = new ArrayList<>();
                    ((String) iterable).codePoints().forEach(cp -> chars.add(new String(Character.toChars(cp))));
                    values = chars;
                } else throw new KraftError("A for loop needs a list, map, text, or range to go through.");
                for (Object value : values) {
                    Environment iteration = new Environment(env); iteration.define(loop.name, value);
                    try { executeBlock(loop.body, iteration); }
                    catch (ContinueSignal ignored) { continue; }
                    catch (BreakSignal ignored) { break; }
                }
                return;
            }
            if (statement instanceof Break) throw new BreakSignal();
            if (statement instanceof Continue) throw new ContinueSignal();
            if (statement instanceof Function) {
                Function function = (Function) statement;
                env.define(function.name, new UserFunction(function.name, function.params, function.body, env, this, null)); return;
            }
            if (statement instanceof ClassDeclaration) {
                ClassDeclaration declaration = (ClassDeclaration) statement;
                env.define(declaration.name, new KraftClass(declaration, env, this)); return;
            }
            throw new KraftError("Unsupported statement.");
        }
        private Object executeParallel(ParallelValue parallel, Environment env) {
            if (parallelWorker) throw new KraftError("Parallel tasks cannot start nested parallel tasks.");
            if (parallel.tasks.isEmpty()) return new ArrayList<>();
            List<String> functionNames = new ArrayList<>();
            List<List<Object>> taskArguments = new ArrayList<>();
            List<Map<String, Object>> taskGlobals = new ArrayList<>();
            for (Call task : parallel.tasks) {
                if (!(task.callee instanceof Variable))
                    throw new KraftError("Each parallel task must call a named Kraft+ function.");
                String name = ((Variable) task.callee).name;
                Object functionValue = env.get(name);
                if (!(functionValue instanceof UserFunction))
                    throw new KraftError("Each parallel task must call a named Kraft+ function.");
                List<Object> args = new ArrayList<>();
                for (Expr arg : task.args) args.add(evaluate(arg, env));
                validateTaskValue(args);
                functionNames.add(name);
                taskArguments.add(copyList(args));
                taskGlobals.add(parallelGlobalSnapshot(((UserFunction) functionValue).closure));
            }
            int threadCount = Math.min(parallel.tasks.size(), Math.max(1, Runtime.getRuntime().availableProcessors()));
            ExecutorService executor = Executors.newFixedThreadPool(threadCount);
            List<Future<TaskResult>> futures = new ArrayList<>();
            for (int i = 0; i < functionNames.size(); i++) {
                final String name = functionNames.get(i);
                final List<Object> args = taskArguments.get(i);
                final Map<String, Object> snapshot = taskGlobals.get(i);
                futures.add(executor.submit(() -> executeParallelWorker(name, args, snapshot)));
            }
            executor.shutdown();

            List<TaskResult> completed = new ArrayList<>();
            List<String> failures = new ArrayList<>();
            for (int i = 0; i < futures.size(); i++) {
                try {
                    TaskResult result = futures.get(i).get();
                    validateTaskValue(result.value);
                    completed.add(result);
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new KraftError("Waiting for parallel tasks was interrupted.");
                } catch (ExecutionException error) {
                    Throwable cause = error.getCause();
                    failures.add("task " + (i + 1) + ": "
                            + (cause instanceof KraftError ? cause.getMessage() : cause.toString()));
                    completed.add(null);
                }
            }
            if (!failures.isEmpty()) throw new KraftError("Parallel task failure(s): " + String.join("; ", failures));

            List<Object> results = new ArrayList<>();
            for (TaskResult result : completed) {
                if (!result.output.isEmpty()) System.out.print(result.output);
                results.add(result.value);
            }
            return results;
        }
        private TaskResult executeParallelWorker(String functionName, List<Object> args,
                                                 Map<String, Object> globalSnapshot) {
            Interpreter worker = new Interpreter(true);
            Set<String> availableNames = new HashSet<>(worker.globals.values.keySet());
            availableNames.addAll(globalSnapshot.keySet());
            for (Stmt statement : program) {
                if (statement instanceof Function) {
                    worker.execute(statement, worker.globals);
                    availableNames.add(((Function) statement).name);
                } else if (statement instanceof ClassDeclaration) {
                    ClassDeclaration declaration = (ClassDeclaration) statement;
                    boolean safe = true;
                    for (Stmt member : declaration.members) {
                        if (member instanceof Field) {
                            Expr value = ((Field) member).value;
                            safe = safe && (value == null || isParallelSafeExpression(value, availableNames));
                        }
                    }
                    if (safe) {
                        worker.execute(statement, worker.globals);
                        availableNames.add(declaration.name);
                    }
                } else if (statement instanceof Declare) {
                    Declare declaration = (Declare) statement;
                    if (isParallelSafeExpression(declaration.value, availableNames)) {
                        worker.execute(statement, worker.globals);
                        availableNames.add(declaration.name);
                    }
                }
            }
            worker.globals.values.putAll(globalSnapshot);
            Object value = worker.globals.get(functionName);
            if (!(value instanceof UserFunction))
                throw new KraftError("Parallel task function '" + functionName + "' is not available in the worker.");

            StringBuilder output = new StringBuilder();
            PARALLEL_OUTPUT.set(output);
            try {
                Object result = ((UserFunction) value).invoke(args);
                validateTaskValue(result);
                return new TaskResult(copyValue(result), output.toString());
            } finally {
                PARALLEL_OUTPUT.remove();
            }
        }
        private static boolean isParallelSafeExpression(Expr expression, Set<String> availableNames) {
            if (expression instanceof Literal) {
                Object value = ((Literal) expression).value;
                return value == null || value instanceof String || value instanceof Boolean
                        || value instanceof BigInteger || value instanceof Double;
            }
            if (expression instanceof Variable) return availableNames.contains(((Variable) expression).name);
            if (expression instanceof Unary) return isParallelSafeExpression(((Unary) expression).value, availableNames);
            if (expression instanceof Binary) {
                Binary binary = (Binary) expression;
                return isParallelSafeExpression(binary.left, availableNames)
                        && isParallelSafeExpression(binary.right, availableNames);
            }
            if (expression instanceof ListValue) {
                for (Expr value : ((ListValue) expression).values)
                    if (!isParallelSafeExpression(value, availableNames)) return false;
                return true;
            }
            if (expression instanceof MapValue) {
                MapValue map = (MapValue) expression;
                for (int i = 0; i < map.keys.size(); i++)
                    if (!isParallelSafeExpression(map.keys.get(i), availableNames)
                            || !isParallelSafeExpression(map.values.get(i), availableNames)) return false;
                return true;
            }
            return false;
        }
        private static void validateTaskValue(Object value) {
            validateTaskValue(value, new IdentityHashMap<>());
        }
        private static void validateTaskValue(Object value, IdentityHashMap<Object, Boolean> seen) {
            if (value == null || value instanceof String || value instanceof Boolean || value instanceof BigInteger) return;
            if (value instanceof Double) {
                if (!Double.isFinite((Double) value)) throw new KraftError("Parallel task values must not contain NaN or infinity.");
                return;
            }
            if (value instanceof List<?>) {
                if (seen.put(value, Boolean.TRUE) != null) throw new KraftError("Parallel task values cannot contain cycles.");
                for (Object item : (List<?>) value) validateTaskValue(item, seen);
                seen.remove(value);
                return;
            }
            if (value instanceof Map<?, ?>) {
                if (seen.put(value, Boolean.TRUE) != null) throw new KraftError("Parallel task values cannot contain cycles.");
                for (Map.Entry<?, ?> entry : ((Map<?, ?>) value).entrySet()) {
                    requireMapKey(entry.getKey());
                    validateTaskValue(entry.getKey(), seen);
                    validateTaskValue(entry.getValue(), seen);
                }
                seen.remove(value);
                return;
            }
            throw new KraftError("Parallel task inputs and results must be serializable scalar, list, or map values.");
        }
        private Map<String, Object> parallelGlobalSnapshot(Environment closure) {
            Set<String> declaredNames = new HashSet<>();
            for (Stmt statement : program) {
                if (statement instanceof Declare) declaredNames.add(((Declare) statement).name);
            }
            Map<String, Object> snapshot = new LinkedHashMap<>();
            Environment current = closure;
            while (current != null) {
                for (Map.Entry<String, Object> entry : current.values.entrySet()) {
                    if (!declaredNames.contains(entry.getKey()) || snapshot.containsKey(entry.getKey())) continue;
                    try {
                        validateTaskValue(entry.getValue());
                        snapshot.put(entry.getKey(), copyValue(entry.getValue()));
                    } catch (KraftError ignored) {
                        continue;
                    }
                }
                current = current.parent;
            }
            return snapshot;
        }
        private static List<Object> copyList(List<Object> values) {
            List<Object> copy = new ArrayList<>();
            for (Object value : values) copy.add(copyValue(value));
            return copy;
        }
        private static Object copyValue(Object value) {
            if (value instanceof List<?>) {
                List<Object> copy = new ArrayList<>();
                for (Object item : (List<?>) value) copy.add(copyValue(item));
                return copy;
            }
            if (value instanceof Map<?, ?>) {
                Map<Object, Object> copy = new LinkedHashMap<>();
                for (Map.Entry<?, ?> entry : ((Map<?, ?>) value).entrySet())
                    copy.put(copyValue(entry.getKey()), copyValue(entry.getValue()));
                return copy;
            }
            return value;
        }
        private Object readTarget(Expr target, Environment env) {
            if (target instanceof Variable) return env.get(((Variable) target).name);
            if (target instanceof Member) {
                Member member = (Member) target;
                Object object = evaluate(member.object, env);
                if (object instanceof Instance && ((Instance) object).fields.containsKey(member.name))
                    return ((Instance) object).fields.get(member.name);
                throw new KraftError("Only existing Kraft+ class fields can be changed with dot notation.");
            }
            if (target instanceof Index) {
                Index index = (Index) target;
                return getIndex(evaluate(index.object, env), evaluate(index.index, env));
            }
            throw new KraftError("Invalid assignment target.");
        }
    }

    private static void printValues(List<Object> values) {
        List<String> display = new ArrayList<>();
        for (Object value : values) display.add(display(value));
        String text = String.join(" ", display) + System.lineSeparator();
        StringBuilder buffered = PARALLEL_OUTPUT.get();
        if (buffered == null) System.out.print(text);
        else buffered.append(text);
    }
    private static String display(Object value) {
        if (value == null) return "None";
        if (value instanceof Boolean) return (Boolean) value ? "True" : "False";
        if (value instanceof List<?>) {
            List<String> parts = new ArrayList<>();
            for (Object item : (List<?>) value) parts.add(repr(item));
            return "[" + String.join(", ", parts) + "]";
        }
        if (value instanceof Map<?, ?>) {
            List<String> parts = new ArrayList<>();
            for (Map.Entry<?, ?> entry : ((Map<?, ?>) value).entrySet())
                parts.add(repr(entry.getKey()) + ": " + repr(entry.getValue()));
            return "{" + String.join(", ", parts) + "}";
        }
        if (value instanceof RangeValue) return "range(" + ((RangeValue) value).start + ", " + ((RangeValue) value).stop + ", " + ((RangeValue) value).step + ")";
        return value.toString();
    }
    private static String repr(Object value) {
        if (value instanceof String) return "'" + ((String) value).replace("\\", "\\\\").replace("'", "\\'") + "'";
        return display(value);
    }
    private static String quote(char value) { return "'" + value + "'"; }
    private static KraftError error(String message, int position) {
        return new KraftError(message + " at position " + position + ".");
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java KraftJavaRuntime <script.kraft>");
            System.exit(2);
        }
        String source = "";
        try {
            source = Files.readString(Path.of(args[0]), StandardCharsets.UTF_8);
            List<Stmt> program = new Parser(new Lexer(source).tokenize()).parse();
            Interpreter interpreter = new Interpreter();
            interpreter.program = program;
            interpreter.executeBlock(new Block(program), interpreter.globals);
        } catch (ReturnSignal error) {
            System.out.println("Kraft+ says: return can only be used inside a function.");
            System.exit(1);
        } catch (BreakSignal error) {
            System.out.println("Kraft+ says: break can only be used inside a loop.");
            System.exit(1);
        } catch (ContinueSignal error) {
            System.out.println("Kraft+ says: continue can only be used inside a loop.");
            System.exit(1);
        } catch (KraftError error) {
            String message = error.getMessage();
            int position = positionIn(message);
            if (position >= 0) {
                int safePosition = Math.min(position, source.length());
                int line = 1, lineStart = 0;
                for (int i = 0; i < safePosition; i++) if (source.charAt(i) == '\n') { line++; lineStart = i + 1; }
                int column = safePosition - lineStart + 1;
                message = "Line " + line + ", column " + column + ": " + message;
            }
            System.out.println("Kraft+ says: " + message);
            System.exit(1);
        } catch (java.io.IOException error) {
            System.out.println("Kraft+ says: Could not read file: " + error.getMessage());
            System.exit(1);
        }
    }
    private static int positionIn(String message) {
        int at = message.lastIndexOf(" at position ");
        if (at < 0) return -1;
        int start = at + " at position ".length(), end = start;
        while (end < message.length() && Character.isDigit(message.charAt(end))) end++;
        if (start == end) return -1;
        try { return Integer.parseInt(message.substring(start, end)); }
        catch (NumberFormatException ignored) { return -1; }
    }
}
