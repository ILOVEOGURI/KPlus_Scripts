from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, List, Optional


class KraftError(Exception):
    pass


@dataclass
class Token:
    type: str
    value: Any
    pos: int


class Lexer:
    KEYWORDS = {
        "let": "LET",
        "var": "LET",
        "func": "FUNC",
        "class": "CLASS",
        "if": "IF",
        "elif": "ELIF",
        "else": "ELSE",
        "while": "WHILE",
        "for": "FOR",
        "in": "IN",
        "break": "BREAK",
        "continue": "CONTINUE",
        "return": "RETURN",
        "print": "PRINT",
        "say": "SAY",
        "ask": "ASK",
        "new": "NEW",
        "true": "TRUE",
        "false": "FALSE",
        "and": "AND",
        "or": "OR",
        "not": "NOT",
        "parallel": "PARALLEL",
        "task": "TASK",
        "Int": "TYPE",
        "int": "TYPE",
        "i32": "TYPE",
        "i64": "TYPE",
        "u32": "TYPE",
        "u64": "TYPE",
        "usize": "TYPE",
        "char": "TYPE",
        "rune": "TYPE",
        "byte": "TYPE",
        "short": "TYPE",
        "long": "TYPE",
        "size_t": "TYPE",
        "auto": "TYPE",
        "Float": "TYPE",
        "float": "TYPE",
        "f32": "TYPE",
        "f64": "TYPE",
        "double": "TYPE",
        "decimal": "TYPE",
        "String": "TYPE",
        "string": "TYPE",
        "str": "TYPE",
        "Bool": "TYPE",
        "bool": "TYPE",
        "Void": "TYPE",
        "void": "TYPE",
    }

    def __init__(self, source: str):
        self.source = source
        self.index = 0
        self.pos = 0

    def tokenize(self):
        tokens: List[Token] = []
        while self.index < len(self.source):
            ch = self.source[self.index]

            if ch in " \t\r":
                self.index += 1
                self.pos += 1
                continue

            if ch == "\n":
                tokens.append(Token("NEWLINE", "\n", self.pos))
                self.index += 1
                self.pos += 1
                continue

            if ch == "#" or self.source.startswith("//", self.index) or self.source.startswith("--", self.index):
                self._skip_line_comment()
                continue

            if self.source.startswith("/*", self.index):
                self._skip_block_comment(tokens)
                continue

            if ch in "{}()[];,.:":
                tokens.append(self._read_punct())
                continue

            if ch in "+-*/%<>=!&|":
                tokens.append(self._read_operator())
                continue

            if ch == '"':
                tokens.append(self._read_string())
                continue

            if ch.isdigit():
                tokens.append(self._read_number())
                continue

            if ch.isalpha() or ch == "_":
                tokens.append(self._read_identifier())
                continue

            raise KraftError(f"Unexpected character {ch!r} at position {self.pos}")

        tokens.append(Token("EOF", None, self.pos))
        return tokens

    def _read_punct(self):
        ch = self.source[self.index]
        if self.source.startswith(":=", self.index):
            start = self.pos
            self.index += 2
            self.pos += 2
            return Token("SHORT_ASSIGN", ":=", start)
        mapping = {
            "{": "LBRACE",
            "}": "RBRACE",
            "(": "LPAREN",
            ")": "RPAREN",
            "[": "LBRACKET",
            "]": "RBRACKET",
            ";": "SEMI",
            ",": "COMMA",
            ".": "DOT",
            ":": "COLON",
        }
        token_type = mapping[ch]
        self.index += 1
        self.pos += 1
        return Token(token_type, ch, self.pos - 1)

    def _skip_line_comment(self):
        while self.index < len(self.source) and self.source[self.index] != "\n":
            self.index += 1
            self.pos += 1

    def _skip_block_comment(self, tokens):
        start = self.pos
        self.index += 2
        self.pos += 2
        while self.index < len(self.source) and not self.source.startswith("*/", self.index):
            if self.source[self.index] == "\n":
                tokens.append(Token("NEWLINE", "\n", self.pos))
            self.index += 1
            self.pos += 1
        if self.index >= len(self.source):
            raise KraftError(f"Unterminated block comment at position {start}")
        self.index += 2
        self.pos += 2

    def _read_operator(self):
        start = self.pos

        if self.source.startswith("->", self.index):
            self.index += 2
            self.pos += 2
            return Token("ARROW", "->", start)
        compound_assignments = {
            "+=": "PLUS_ASSIGN",
            "-=": "MINUS_ASSIGN",
            "*=": "STAR_ASSIGN",
            "/=": "SLASH_ASSIGN",
            "%=": "MOD_ASSIGN",
        }
        for spelling, token_type in compound_assignments.items():
            if self.source.startswith(spelling, self.index):
                self.index += 2
                self.pos += 2
                return Token(token_type, spelling, start)
        if self.source.startswith("==", self.index):
            self.index += 2
            self.pos += 2
            return Token("EQ", "==", start)
        if self.source.startswith("!=", self.index):
            self.index += 2
            self.pos += 2
            return Token("NE", "!=", start)
        if self.source.startswith("<=", self.index):
            self.index += 2
            self.pos += 2
            return Token("LE", "<=", start)
        if self.source.startswith(">=", self.index):
            self.index += 2
            self.pos += 2
            return Token("GE", ">=", start)
        if self.source.startswith("&&", self.index):
            self.index += 2
            self.pos += 2
            return Token("AND", "&&", start)
        if self.source.startswith("||", self.index):
            self.index += 2
            self.pos += 2
            return Token("OR", "||", start)

        ch = self.source[self.index]
        mapping = {
            "=": "ASSIGN",
            "+": "PLUS",
            "-": "MINUS",
            "*": "STAR",
            "/": "SLASH",
            "%": "MOD",
            "<": "LT",
            ">": "GT",
            "!": "NOT",
            "&": "AMP",
            "|": "PIPE",
        }
        if ch not in mapping:
            raise KraftError(f"Unsupported operator {ch!r} at position {self.pos}")
        self.index += 1
        self.pos += 1
        return Token(mapping[ch], ch, start)

    def _read_string(self):
        self.index += 1
        self.pos += 1
        chars: List[str] = []
        while self.index < len(self.source):
            ch = self.source[self.index]
            if ch == '"':
                self.index += 1
                self.pos += 1
                return Token("STRING", "".join(chars), self.pos)
            if ch == "\\":
                self.index += 1
                self.pos += 1
                if self.index >= len(self.source):
                    raise KraftError("Unterminated string literal")
                esc = self.source[self.index]
                mapping = {"n": "\n", "t": "\t", "\\": "\\", '"': '"'}
                chars.append(mapping.get(esc, esc))
                self.index += 1
                self.pos += 1
                continue
            chars.append(ch)
            self.index += 1
            self.pos += 1
        raise KraftError("Unterminated string literal")

    def _read_number(self):
        start = self.pos
        digits: List[str] = []
        while self.index < len(self.source) and self.source[self.index].isdigit():
            digits.append(self.source[self.index])
            self.index += 1
            self.pos += 1
        if self.index < len(self.source) and self.source[self.index] == '.':
            digits.append('.')
            self.index += 1
            self.pos += 1
            while self.index < len(self.source) and self.source[self.index].isdigit():
                digits.append(self.source[self.index])
                self.index += 1
                self.pos += 1
            return Token("NUMBER", float("".join(digits)), start)
        return Token("NUMBER", int("".join(digits)), start)

    def _read_identifier(self):
        start = self.pos
        chars: List[str] = []
        while self.index < len(self.source) and (self.source[self.index].isalnum() or self.source[self.index] == "_"):
            chars.append(self.source[self.index])
            self.index += 1
            self.pos += 1
        text = "".join(chars)
        return Token(self.KEYWORDS.get(text, "IDENT"), text, start)


@dataclass
class Program:
    statements: List[Any] = field(default_factory=list)


@dataclass
class Block:
    statements: List[Any] = field(default_factory=list)


@dataclass
class VarDecl:
    name: str
    type_name: Optional[str]
    value: Any


@dataclass
class Assign:
    target: Any
    value: Any
    operator: str = "="


@dataclass
class PrintStmt:
    expressions: List[Any]


@dataclass
class ReturnStmt:
    expr: Any


@dataclass
class IfStmt:
    condition: Any
    then_block: Block
    else_block: Optional[Block]


@dataclass
class WhileStmt:
    condition: Any
    body: Block


@dataclass
class ForStmt:
    variable: str
    iterable: Any
    body: Block


@dataclass
class BreakStmt:
    pass


@dataclass
class ContinueStmt:
    pass


@dataclass
class FunctionDef:
    name: str
    params: List[tuple]
    return_type: Optional[str]
    body: Block


@dataclass
class ClassDef:
    name: str
    members: List[Any]


@dataclass
class FieldDecl:
    name: str
    type_name: Optional[str]
    value: Any = None


@dataclass
class Literal:
    value: Any


@dataclass
class Var:
    name: str


@dataclass
class BinaryOp:
    left: Any
    op: str
    right: Any


@dataclass
class UnaryOp:
    op: str
    expr: Any


@dataclass
class Call:
    callee: Any
    args: List[Any]


@dataclass
class MemberAccess:
    obj: Any
    member: str


@dataclass
class NewExpr:
    class_name: str
    args: List[Any]


@dataclass
class ListLiteral:
    elements: List[Any]


@dataclass
class IndexAccess:
    obj: Any
    index: Any


@dataclass
class MapLiteral:
    entries: List[tuple]


@dataclass
class ParallelExpr:
    tasks: List[Call]


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.index = 0

    def parse(self):
        statements: List[Any] = []
        while not self._check("EOF"):
            if self._match("NEWLINE"):
                continue
            statements.append(self._parse_statement())
        return Program(statements)

    def _parse_statement(self):
        if self._match("LET"):
            if self._check("IDENT") and self._peek().value == "mut":
                self.index += 1
            name = self._expect("IDENT").value
            type_name = None
            if self._match("COLON"):
                type_name = self._expect("TYPE").value
            self._expect("ASSIGN")
            value = self._parse_expression()
            self._consume_optional_semi()
            return VarDecl(name, type_name, value)

        if self._check("IDENT") and self._peek_next().type == "SHORT_ASSIGN":
            name = self._peek().value
            self.index += 2
            value = self._parse_expression()
            self._consume_optional_semi()
            return VarDecl(name, None, value)

        if self._match("PRINT"):
            self._expect("LPAREN")
            return self._parse_output(parenthesized=True)

        if self._match("SAY"):
            return self._parse_output(parenthesized=self._match("LPAREN"))

        if self._match("BREAK"):
            self._consume_optional_semi()
            return BreakStmt()

        if self._match("CONTINUE"):
            self._consume_optional_semi()
            return ContinueStmt()

        if self._match("RETURN"):
            value = None
            if not self._check("SEMI") and not self._check("NEWLINE") and not self._check("RBRACE") and not self._check("EOF"):
                value = self._parse_expression()
            self._consume_optional_semi()
            return ReturnStmt(value)

        if self._match("IF"):
            return self._parse_if_statement()

        if self._match("WHILE"):
            condition = self._parse_expression()
            body = self._parse_block()
            return WhileStmt(condition, body)

        if self._match("FOR"):
            variable = self._expect("IDENT").value
            self._expect("IN")
            iterable = self._parse_expression()
            body = self._parse_block()
            return ForStmt(variable, iterable, body)

        if self._match("FUNC"):
            name = self._expect("IDENT").value
            self._expect("LPAREN")
            params: List[tuple] = []
            if not self._check("RPAREN"):
                while True:
                    param_name = self._expect("IDENT").value
                    self._expect("COLON")
                    param_type = self._expect("TYPE").value
                    params.append((param_name, param_type))
                    if not self._match("COMMA"):
                        break
            self._expect("RPAREN")
            return_type = None
            if self._match("ARROW"):
                return_type = self._expect("TYPE").value
            body = self._parse_block()
            return FunctionDef(name, params, return_type, body)

        if self._match("CLASS"):
            name = self._expect("IDENT").value
            self._expect("LBRACE")
            members: List[Any] = []
            while not self._check("RBRACE"):
                if self._match("NEWLINE"):
                    continue
                if self._check("FUNC"):
                    members.append(self._parse_statement())
                    continue

                field_name = self._expect("IDENT").value
                self._expect("COLON")
                field_type = self._expect("TYPE").value
                value = None
                if self._match("ASSIGN"):
                    value = self._parse_expression()
                self._consume_optional_semi()
                members.append(FieldDecl(field_name, field_type, value))
            self._expect("RBRACE")
            return ClassDef(name, members)

        expr = self._parse_expression()
        assignment_operators = {
            "ASSIGN": "=",
            "PLUS_ASSIGN": "+",
            "MINUS_ASSIGN": "-",
            "STAR_ASSIGN": "*",
            "SLASH_ASSIGN": "/",
            "MOD_ASSIGN": "%",
        }
        operator = next(
            (value for token_type, value in assignment_operators.items() if self._match(token_type)),
            None,
        )
        if operator is not None:
            value = self._parse_expression()
            self._consume_optional_semi()
            if isinstance(expr, (Var, MemberAccess, IndexAccess)):
                return Assign(expr, value, operator)
            raise KraftError("Only variables, class fields, and list or map items can be assigned.")

        self._consume_optional_semi()
        return expr

    def _parse_if_statement(self):
        condition = self._parse_expression()
        then_block = self._parse_block()
        else_block = None
        while self._match("NEWLINE"):
            pass
        if self._match("ELIF"):
            else_block = Block([self._parse_if_statement()])
        elif self._match("ELSE"):
            if self._match("IF"):
                else_block = Block([self._parse_if_statement()])
            else:
                else_block = self._parse_block()
        return IfStmt(condition, then_block, else_block)

    def _parse_block(self):
        self._expect("LBRACE")
        statements: List[Any] = []
        while not self._check("RBRACE"):
            if self._match("NEWLINE"):
                continue
            statements.append(self._parse_statement())
        self._expect("RBRACE")
        return Block(statements)

    def _consume_optional_semi(self):
        self._match("SEMI")
        while self._match("NEWLINE"):
            pass

    def _parse_output(self, parenthesized):
        expressions: List[Any] = []
        if parenthesized:
            if not self._check("RPAREN"):
                while True:
                    expressions.append(self._parse_expression())
                    if not self._match("COMMA"):
                        break
            self._expect("RPAREN")
        else:
            while True:
                expressions.append(self._parse_expression())
                if not self._match("COMMA"):
                    break
        self._consume_optional_semi()
        return PrintStmt(expressions)

    def _parse_expression(self):
        return self._parse_or()

    def _parse_or(self):
        expr = self._parse_and()
        while self._match("OR"):
            expr = BinaryOp(expr, "or", self._parse_and())
        return expr

    def _parse_and(self):
        expr = self._parse_equality()
        while self._match("AND"):
            expr = BinaryOp(expr, "and", self._parse_equality())
        return expr

    def _parse_equality(self):
        expr = self._parse_comparison()
        while True:
            if self._match("EQ"):
                expr = BinaryOp(expr, "==", self._parse_comparison())
            elif self._match("NE"):
                expr = BinaryOp(expr, "!=", self._parse_comparison())
            else:
                break
        return expr

    def _parse_comparison(self):
        expr = self._parse_additive()
        while True:
            if self._match("LT"):
                expr = BinaryOp(expr, "<", self._parse_additive())
            elif self._match("GT"):
                expr = BinaryOp(expr, ">", self._parse_additive())
            elif self._match("LE"):
                expr = BinaryOp(expr, "<=", self._parse_additive())
            elif self._match("GE"):
                expr = BinaryOp(expr, ">=", self._parse_additive())
            elif self._match("IN"):
                expr = BinaryOp(expr, "in", self._parse_additive())
            else:
                break
        return expr

    def _parse_additive(self):
        expr = self._parse_multiplicative()
        while True:
            if self._match("PLUS"):
                expr = BinaryOp(expr, "+", self._parse_multiplicative())
            elif self._match("MINUS"):
                expr = BinaryOp(expr, "-", self._parse_multiplicative())
            else:
                break
        return expr

    def _parse_multiplicative(self):
        expr = self._parse_unary()
        while True:
            if self._match("STAR"):
                expr = BinaryOp(expr, "*", self._parse_unary())
            elif self._match("SLASH"):
                expr = BinaryOp(expr, "/", self._parse_unary())
            elif self._match("MOD"):
                expr = BinaryOp(expr, "%", self._parse_unary())
            else:
                break
        return expr

    def _parse_unary(self):
        if self._match("NOT"):
            return UnaryOp("not", self._parse_unary())
        if self._match("MINUS"):
            return UnaryOp("-", self._parse_unary())
        return self._parse_postfix()

    def _parse_postfix(self):
        expr = self._parse_primary()
        while True:
            if self._match("DOT"):
                member = self._expect("IDENT").value
                expr = MemberAccess(expr, member)
            elif self._match("LBRACKET"):
                index = self._parse_expression()
                self._expect("RBRACKET")
                expr = IndexAccess(expr, index)
            elif self._match("LPAREN"):
                args: List[Any] = []
                if not self._check("RPAREN"):
                    while True:
                        args.append(self._parse_expression())
                        if not self._match("COMMA"):
                            break
                self._expect("RPAREN")
                expr = Call(expr, args)
            else:
                break
        return expr

    def _parse_primary(self):
        if self._match("NUMBER"):
            return Literal(self._previous().value)
        if self._match("STRING"):
            return Literal(self._previous().value)
        if self._match("TRUE"):
            return Literal(True)
        if self._match("FALSE"):
            return Literal(False)
        if self._match("IDENT"):
            return Var(self._previous().value)
        if self._match("ASK"):
            if self._check("STRING"):
                prompt = Literal(self._peek().value)
                self.index += 1
                return Call(Var("ask"), [prompt])
            return Var("ask")
        if self._match("LBRACKET"):
            elements: List[Any] = []
            while self._match("NEWLINE"):
                pass
            if not self._check("RBRACKET"):
                while True:
                    elements.append(self._parse_expression())
                    while self._match("NEWLINE"):
                        pass
                    if not self._match("COMMA"):
                        break
                    while self._match("NEWLINE"):
                        pass
                    if self._check("RBRACKET"):
                        break
            self._expect("RBRACKET")
            return ListLiteral(elements)
        if self._match("LBRACE"):
            entries = []
            while self._match("NEWLINE"):
                pass
            if not self._check("RBRACE"):
                while True:
                    key = self._parse_expression()
                    self._expect("COLON")
                    value = self._parse_expression()
                    entries.append((key, value))
                    while self._match("NEWLINE"):
                        pass
                    if not self._match("COMMA"):
                        break
                    while self._match("NEWLINE"):
                        pass
                    if self._check("RBRACE"):
                        break
            self._expect("RBRACE")
            return MapLiteral(entries)
        if self._match("NEW"):
            class_name = self._expect("IDENT").value
            self._expect("LPAREN")
            args: List[Any] = []
            if not self._check("RPAREN"):
                while True:
                    args.append(self._parse_expression())
                    if not self._match("COMMA"):
                        break
            self._expect("RPAREN")
            return NewExpr(class_name, args)
        if self._match("PARALLEL"):
            self._expect("LBRACE")
            tasks = []
            while not self._check("RBRACE"):
                if self._match("NEWLINE"):
                    continue
                self._expect("TASK")
                function = self._expect("IDENT").value
                self._expect("LPAREN")
                args = []
                if not self._check("RPAREN"):
                    while True:
                        args.append(self._parse_expression())
                        if not self._match("COMMA"):
                            break
                self._expect("RPAREN")
                tasks.append(Call(Var(function), args))
                self._consume_optional_semi()
            self._expect("RBRACE")
            return ParallelExpr(tasks)
        if self._match("LPAREN"):
            expr = self._parse_expression()
            self._expect("RPAREN")
            return expr
        raise KraftError(f"Unexpected token {self._peek().type} at position {self._peek().pos}")

    def _peek(self):
        return self.tokens[self.index]

    def _peek_next(self):
        next_index = min(self.index + 1, len(self.tokens) - 1)
        return self.tokens[next_index]

    def _previous(self):
        return self.tokens[self.index - 1]

    def _check(self, token_type):
        return self._peek().type == token_type

    def _match(self, token_type):
        if self._check(token_type):
            self.index += 1
            return True
        return False

    def _expect(self, token_type):
        if not self._check(token_type):
            expected_names = {
                "IDENT": "a name",
                "TYPE": "a type name",
                "ASSIGN": "=",
                "LPAREN": "(",
                "RPAREN": ")",
                "LBRACE": "{",
                "RBRACE": "}",
                "COLON": ":",
                "COMMA": ",",
            }
            actual_names = {
                "EOF": "the end of the file",
                "NEWLINE": "a new line",
                "IDENT": "a name",
                "NUMBER": "a number",
                "STRING": "text in quotation marks",
            }
            expected = expected_names.get(token_type, token_type.lower().replace("_", " "))
            actual = actual_names.get(self._peek().type, self._peek().type.lower().replace("_", " "))
            raise KraftError(f"I expected {expected}, but found {actual} at position {self._peek().pos}.")
        token = self._peek()
        self.index += 1
        return token


class Environment:
    def __init__(self, parent=None):
        self.parent = parent
        self.values = {}

    def define(self, name, value):
        self.values[name] = value

    def get(self, name):
        if name in self.values:
            return self.values[name]
        if self.parent is not None:
            return self.parent.get(name)
        raise KraftError(
            f"I don't know the variable '{name}'. Create it first, for example: let {name} = 10"
        )

    def assign(self, name, value):
        if name in self.values:
            self.values[name] = value
            return
        if self.parent is not None:
            self.parent.assign(name, value)
            return
        raise KraftError(
            f"I don't know the variable '{name}'. Create it with let {name} = ... before changing it."
        )


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


class FunctionObject:
    def __init__(self, name, params, return_type, body, closure):
        self.name = name
        self.params = params
        self.return_type = return_type
        self.body = body
        self.closure = closure

    def call(self, interpreter, args, receiver=None):
        if len(args) != len(self.params):
            raise KraftError(
                f"Function '{self.name}' needs {len(self.params)} argument(s), but got {len(args)}."
            )
        local_env = Environment(self.closure)
        if receiver is not None:
            local_env.define("self", receiver)
            local_env.define("this", receiver)
            for field_name, value in receiver.fields.items():
                local_env.define(field_name, value)
        for (param_name, _), arg in zip(self.params, args):
            local_env.define(param_name, arg)
        try:
            interpreter.execute_block(self.body, local_env)
        except ReturnSignal as signal:
            return signal.value
        except BreakSignal:
            raise KraftError("break can only be used inside a loop.")
        except ContinueSignal:
            raise KraftError("continue can only be used inside a loop.")
        return None


class ClassObject:
    def __init__(self, name, members, closure):
        self.name = name
        self.closure = closure
        self.methods = {}
        self.fields = {}
        for member in members:
            if isinstance(member, FunctionDef):
                self.methods[member.name] = FunctionObject(
                    member.name, member.params, member.return_type, member.body, closure
                )
            elif isinstance(member, FieldDecl):
                self.fields[member.name] = member

    def instantiate(self, interpreter, args):
        instance = ClassInstance(self, interpreter)
        field_env = Environment(self.closure)
        field_env.define("self", instance)
        field_env.define("this", instance)
        for field_name, declaration in self.fields.items():
            value = interpreter.evaluate(declaration.value, field_env) if declaration.value is not None else None
            instance.set_member(field_name, value)
            field_env.define(field_name, value)
        init = self.methods.get("init")
        if init is not None:
            init.call(interpreter, args, instance)
        elif args:
            raise KraftError(f"Class '{self.name}' has no init method and does not take arguments.")
        return instance


class ClassInstance:
    def __init__(self, class_obj, interpreter):
        self.class_obj = class_obj
        self.interpreter = interpreter
        self.fields = {}

    def get_member(self, name):
        if name in self.fields:
            return self.fields[name]
        if name in self.class_obj.methods:
            method = self.class_obj.methods[name]
            return lambda *args: method.call(self.interpreter, list(args), self)
        raise KraftError(f"Unknown member: {name}")

    def set_member(self, name, value):
        self.fields[name] = value


class BuiltinFunction:
    def __init__(self, name, func):
        self.name = name
        self.func = func

    def call(self, interpreter, args):
        return self.func(interpreter, args)


class UiWindow:
    def __init__(self, root, toolkit):
        self.root = root
        self.toolkit = toolkit


class UiLabel:
    def __init__(self, widget):
        self.widget = widget


class GameWindow:
    def __init__(self, pygame, screen, clock, title, width, height):
        self.pygame = pygame
        self.screen = screen
        self.clock = clock
        self.title = title
        self.width = width
        self.height = height
        self.running = False
        self.delta_seconds = 0.0
        self.keys = None
        self.mouse_x = 0
        self.mouse_y = 0
        self.mouse_buttons = ()


class Interpreter:
    def __init__(self, source_path=None, parallel_worker=False):
        self.source_path = source_path
        self.parallel_worker = parallel_worker
        self.global_env = Environment()
        self._register_builtins()
        if parallel_worker:
            self._disable_parallel_side_effects()

    def _disable_parallel_side_effects(self):
        def unavailable(name):
            def reject(interpreter, args):
                raise KraftError(f"{name}() cannot be used inside a parallel task.")
            return BuiltinFunction(name, reject)

        for name in (
            "ask", "scan", "uiWindow", "uiLabel", "uiSetText", "uiButton",
            "uiChooseVideo", "playVideo", "uiRun", "gameWindow", "gameLoop",
            "gameClear", "gameRect", "gameCircle", "gameText", "gameKeyDown",
            "gameMouseDown", "gameMouseX", "gameMouseY", "gameDelta", "gameQuit",
        ):
            self.global_env.define(name, unavailable(name))

    def _register_builtins(self):
        def builtin_print(interpreter, args):
            if not args:
                print()
            else:
                print(*args)
            return None

        def builtin_scan(interpreter, args):
            if len(args) > 1:
                raise KraftError("ask() takes one prompt at most, like: ask(\"What is your name? \")")
            if args and not isinstance(args[0], str):
                raise KraftError("The ask() prompt needs to be text inside quotation marks.")
            return input(args[0] if args else "")

        def builtin_len(interpreter, args):
            if len(args) != 1:
                raise KraftError("len(value) needs exactly one value.")
            if not isinstance(args[0], (str, list, dict, range)):
                raise KraftError("len() works with text, lists, maps, and ranges.")
            try:
                return len(args[0])
            except TypeError as error:
                raise KraftError("That value does not have a length.") from error

        def builtin_range(interpreter, args):
            if not 1 <= len(args) <= 3 or any(type(value) is not int for value in args):
                raise KraftError("range() needs one, two, or three whole-number arguments.")
            if len(args) == 3 and args[2] == 0:
                raise KraftError("range() cannot count by zero.")
            return range(*args)

        def builtin_to_int(interpreter, args):
            if len(args) != 1:
                raise KraftError("toInt(value) needs exactly one value.")
            try:
                return int(args[0])
            except (TypeError, ValueError, OverflowError) as error:
                raise KraftError("toInt() needs text or a number that can become a whole number.") from error

        def builtin_to_float(interpreter, args):
            if len(args) != 1:
                raise KraftError("toFloat(value) needs exactly one value.")
            try:
                return float(args[0])
            except (TypeError, ValueError, OverflowError) as error:
                raise KraftError("toFloat() needs text or a number.") from error

        def builtin_to_text(interpreter, args):
            if len(args) != 1:
                raise KraftError("toText(value) needs exactly one value.")
            return str(args[0])

        def builtin_abs(interpreter, args):
            if len(args) != 1 or not isinstance(args[0], (int, float)):
                raise KraftError("abs(value) needs one number.")
            return abs(args[0])

        def builtin_min_max(interpreter, args, function, name):
            if not args:
                raise KraftError(f"{name}() needs at least one value.")
            values = args[0] if len(args) == 1 and isinstance(args[0], (list, range)) else args
            if not values:
                raise KraftError(f"{name}() cannot choose from an empty list.")
            try:
                return function(values)
            except TypeError as error:
                raise KraftError(f"{name}() needs values that can be compared.") from error

        def builtin_min(interpreter, args):
            return builtin_min_max(interpreter, args, min, "min")

        def builtin_max(interpreter, args):
            return builtin_min_max(interpreter, args, max, "max")

        def builtin_round(interpreter, args):
            if not 1 <= len(args) <= 2 or not isinstance(args[0], (int, float)):
                raise KraftError("round(number) or round(number, decimalPlaces) needs a number.")
            if len(args) == 2 and type(args[1]) is not int:
                raise KraftError("The decimalPlaces value must be a whole number.")
            return round(*args)

        def builtin_random_int(interpreter, args):
            if len(args) != 2 or any(type(value) is not int for value in args):
                raise KraftError("randomInt(low, high) needs two whole numbers.")
            if args[0] > args[1]:
                raise KraftError("randomInt() needs low to be less than or equal to high.")
            import random

            return random.randint(args[0], args[1])

        def builtin_random_choice(interpreter, args):
            if len(args) != 1 or not isinstance(args[0], list) or not args[0]:
                raise KraftError("randomChoice(list) needs a non-empty list.")
            import random

            return random.choice(args[0])

        def builtin_sum(interpreter, args):
            if len(args) != 1 or not isinstance(args[0], list):
                raise KraftError("sum(list) needs one list of numbers.")
            if any(not isinstance(value, (int, float)) or isinstance(value, bool) for value in args[0]):
                raise KraftError("Every item passed to sum() must be a number.")
            return sum(args[0])

        def builtin_sorted(interpreter, args):
            if len(args) != 1 or not isinstance(args[0], (list, str)):
                raise KraftError("sorted(listOrText) needs one list or text value.")
            try:
                return sorted(args[0])
            except TypeError as error:
                raise KraftError("The list items must be the same kind of sortable value.") from error

        def builtin_contains(interpreter, args):
            if len(args) != 2 or not isinstance(args[0], (list, dict, str)):
                raise KraftError("contains(listOrMapOrText, value) needs a collection and a value.")
            try:
                return args[1] in args[0]
            except TypeError as error:
                raise KraftError("This value cannot be searched for in that collection.") from error

        def builtin_keys(interpreter, args):
            if len(args) != 1 or not isinstance(args[0], dict):
                raise KraftError("keys(map) needs one map.")
            return list(args[0].keys())

        def builtin_values(interpreter, args):
            if len(args) != 1 or not isinstance(args[0], dict):
                raise KraftError("values(map) needs one map.")
            return list(args[0].values())

        def builtin_join(interpreter, args):
            if (
                len(args) != 2
                or not isinstance(args[0], list)
                or not isinstance(args[1], str)
                or any(not isinstance(value, str) for value in args[0])
            ):
                raise KraftError("join(listOfText, separator) needs a list of text and a text separator.")
            return args[1].join(args[0])

        def builtin_split(interpreter, args):
            if len(args) not in (1, 2) or not isinstance(args[0], str):
                raise KraftError("split(text, separator) needs text and an optional text separator.")
            if len(args) == 2 and (not isinstance(args[1], str) or not args[1]):
                raise KraftError("split() separator must be non-empty text.")
            return args[0].split(*args[1:])

        def builtin_text_method(interpreter, args, method, name, expected_count):
            if len(args) != expected_count or not isinstance(args[0], str):
                raise KraftError(f"{name}() needs text and the expected arguments.")
            if any(not isinstance(value, str) for value in args[1:]):
                raise KraftError(f"Every argument to {name}() after the text must also be text.")
            return getattr(args[0], method)(*args[1:])

        def builtin_sqrt(interpreter, args):
            import math

            if len(args) != 1 or not isinstance(args[0], (int, float)) or isinstance(args[0], bool):
                raise KraftError("sqrt(number) needs one non-negative number.")
            try:
                return math.sqrt(args[0])
            except ValueError as error:
                raise KraftError("sqrt() cannot use a negative number.") from error

        def builtin_math_function(interpreter, args, name, operation):
            import math

            if len(args) != 1 or not isinstance(args[0], (int, float)) or isinstance(args[0], bool):
                raise KraftError(f"{name}(number) needs one number.")
            try:
                return operation(args[0])
            except (ValueError, OverflowError) as error:
                raise KraftError(f"{name}() could not calculate that value.") from error

        def load_pygame():
            try:
                import pygame
            except ImportError as error:
                raise KraftError(
                    "Pygame games need the optional pygame package. Install it with: python -m pip install pygame-ce"
                ) from error
            return pygame

        def require_game_window(value, function_name):
            if not isinstance(value, GameWindow):
                raise KraftError(f"{function_name}() needs a game window made with gameWindow().")
            return value

        def game_color(pygame, value):
            try:
                if isinstance(value, str):
                    return pygame.Color(value)
                if isinstance(value, list) and len(value) in (3, 4):
                    if any(type(channel) is not int or not 0 <= channel <= 255 for channel in value):
                        raise KraftError("Color list values must be whole numbers from 0 to 255.")
                    return pygame.Color(*value)
            except (TypeError, ValueError) as error:
                raise KraftError(f"Unknown game color: {value!r}. Try 'white', 'black', 'red', or [R, G, B].") from error
            raise KraftError("A game color must be a color name or a list like [255, 0, 0].")

        def game_number(value, name):
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise KraftError(f"{name} must be a number.")
            return value

        def builtin_game_window(interpreter, args):
            if (
                len(args) != 3
                or not isinstance(args[0], str)
                or type(args[1]) is not int
                or type(args[2]) is not int
                or args[1] < 1
                or args[2] < 1
            ):
                raise KraftError("gameWindow(title, width, height) needs a title and positive whole-number dimensions.")
            pygame = load_pygame()
            try:
                pygame.init()
                screen = pygame.display.set_mode((args[1], args[2]))
                pygame.display.set_caption(args[0])
            except pygame.error as error:
                pygame.quit()
                raise KraftError(f"Pygame could not open a window: {error}") from error
            return GameWindow(pygame, screen, pygame.time.Clock(), args[0], args[1], args[2])

        def builtin_game_loop(interpreter, args):
            if len(args) not in (2, 3) or not isinstance(args[1], FunctionObject):
                raise KraftError("gameLoop(window, frameFunction, fps) needs a window, a Kraft+ function, and optional FPS.")
            window = require_game_window(args[0], "gameLoop")
            fps = args[2] if len(args) == 3 else 60
            if type(fps) is not int or not 1 <= fps <= 240:
                raise KraftError("gameLoop() FPS must be a whole number from 1 to 240.")
            window.running = True
            try:
                while window.running:
                    window.delta_seconds = window.clock.tick(fps) / 1000.0
                    for event in window.pygame.event.get():
                        if event.type == window.pygame.QUIT:
                            window.running = False
                    if not window.running:
                        break
                    window.keys = window.pygame.key.get_pressed()
                    window.mouse_x, window.mouse_y = window.pygame.mouse.get_pos()
                    window.mouse_buttons = window.pygame.mouse.get_pressed()
                    args[1].call(interpreter, [])
                    window.pygame.display.flip()
            finally:
                window.running = False
                window.pygame.quit()
            return None

        def builtin_game_clear(interpreter, args):
            if len(args) != 2:
                raise KraftError("gameClear(window, color) needs a game window and a color.")
            window = require_game_window(args[0], "gameClear")
            window.screen.fill(game_color(window.pygame, args[1]))
            return None

        def builtin_game_rect(interpreter, args):
            if len(args) != 6:
                raise KraftError("gameRect(window, x, y, width, height, color) needs six arguments.")
            window = require_game_window(args[0], "gameRect")
            x, y, width, height = [
                game_number(value, name)
                for value, name in zip(args[1:5], ("x", "y", "width", "height"))
            ]
            if width <= 0 or height <= 0:
                raise KraftError("gameRect() width and height must be greater than zero.")
            window.pygame.draw.rect(
                window.screen,
                game_color(window.pygame, args[5]),
                window.pygame.Rect(round(x), round(y), round(width), round(height)),
            )
            return None

        def builtin_game_circle(interpreter, args):
            if len(args) != 5:
                raise KraftError("gameCircle(window, x, y, radius, color) needs five arguments.")
            window = require_game_window(args[0], "gameCircle")
            x, y, radius = [
                game_number(value, name)
                for value, name in zip(args[1:4], ("x", "y", "radius"))
            ]
            if radius <= 0:
                raise KraftError("gameCircle() radius must be greater than zero.")
            window.pygame.draw.circle(
                window.screen,
                game_color(window.pygame, args[4]),
                (round(x), round(y)),
                round(radius),
            )
            return None

        def builtin_game_text(interpreter, args):
            if len(args) != 6 or not isinstance(args[1], str):
                raise KraftError("gameText(window, text, x, y, size, color) needs text, position, size, and color.")
            window = require_game_window(args[0], "gameText")
            x = game_number(args[2], "x")
            y = game_number(args[3], "y")
            size = args[4]
            if type(size) is not int or size < 1:
                raise KraftError("gameText() size must be a positive whole number.")
            font = window.pygame.font.Font(None, size)
            image = font.render(args[1], True, game_color(window.pygame, args[5]))
            window.screen.blit(image, (round(x), round(y)))
            return None

        def builtin_game_key_down(interpreter, args):
            if len(args) != 2 or not isinstance(args[1], str):
                raise KraftError("gameKeyDown(window, keyName) needs a window and key name such as 'left' or 'space'.")
            window = require_game_window(args[0], "gameKeyDown")
            if window.keys is None:
                return False
            try:
                key_code = window.pygame.key.key_code(args[1])
            except ValueError as error:
                raise KraftError(f"Unknown Pygame key name: {args[1]!r}.") from error
            return bool(window.keys[key_code])

        def builtin_game_mouse_down(interpreter, args):
            if len(args) not in (1, 2):
                raise KraftError("gameMouseDown(window, button) needs a window and optional mouse button number.")
            window = require_game_window(args[0], "gameMouseDown")
            button = args[1] if len(args) == 2 else 1
            if type(button) is not int or not 1 <= button <= 3:
                raise KraftError("gameMouseDown() button must be 1 (left), 2 (middle), or 3 (right).")
            return len(window.mouse_buttons) >= button and bool(window.mouse_buttons[button - 1])

        def builtin_game_mouse_position(interpreter, args, axis):
            if len(args) != 1:
                raise KraftError(f"gameMouse{axis.upper()}(window) needs one game window.")
            window = require_game_window(args[0], f"gameMouse{axis.upper()}")
            return window.mouse_x if axis == "x" else window.mouse_y

        def builtin_game_delta(interpreter, args):
            if len(args) != 1:
                raise KraftError("gameDelta(window) needs one game window.")
            return require_game_window(args[0], "gameDelta").delta_seconds

        def builtin_game_quit(interpreter, args):
            if len(args) != 1:
                raise KraftError("gameQuit(window) needs one game window.")
            require_game_window(args[0], "gameQuit").running = False
            return None

        def builtin_ui_window(interpreter, args):
            if len(args) != 3 or not isinstance(args[0], str) or not all(isinstance(value, int) for value in args[1:]):
                raise KraftError("uiWindow(title, width, height) expects a String and two Int values")
            import tkinter as tk
            from tkinter import ttk

            root = tk.Tk()
            root.title(args[0])
            root.geometry(f"{args[1]}x{args[2]}")
            root.minsize(args[1], args[2])
            return UiWindow(root, ttk)

        def builtin_ui_label(interpreter, args):
            if len(args) != 2 or not isinstance(args[0], UiWindow) or not isinstance(args[1], str):
                raise KraftError("uiLabel(window, text) expects a window and a String")
            widget = args[0].toolkit.Label(args[0].root, text=args[1], wraplength=480, justify="left")
            widget.pack(anchor="w", padx=20, pady=8)
            return UiLabel(widget)

        def builtin_ui_set_text(interpreter, args):
            if len(args) != 2 or not isinstance(args[0], UiLabel) or not isinstance(args[1], str):
                raise KraftError("uiSetText(label, text) expects a label and a String")
            args[0].widget.configure(text=args[1])
            return None

        def builtin_ui_button(interpreter, args):
            if (
                len(args) != 3
                or not isinstance(args[0], UiWindow)
                or not isinstance(args[1], str)
                or not isinstance(args[2], FunctionObject)
            ):
                raise KraftError("uiButton(window, text, function) expects a window, String, and Kraft+ function")
            button = args[0].toolkit.Button(
                args[0].root,
                text=args[1],
                command=lambda: args[2].call(interpreter, []),
            )
            button.pack(anchor="w", padx=20, pady=6)
            return None

        def builtin_ui_choose_video(interpreter, args):
            if len(args) != 1 or not isinstance(args[0], UiWindow):
                raise KraftError("uiChooseVideo(window) expects a window")
            from tkinter import filedialog

            return filedialog.askopenfilename(
                parent=args[0].root,
                title="Choose an MP4 or MKV video",
                filetypes=[
                    ("Video files", "*.mp4 *.mkv"),
                    ("MP4 video", "*.mp4"),
                    ("MKV video", "*.mkv"),
                ],
            )

        def builtin_play_video(interpreter, args):
            if (
                len(args) != 2
                or not isinstance(args[0], UiWindow)
                or not isinstance(args[1], str)
                or not args[1]
            ):
                raise KraftError("playVideo(window, path) expects a window and a non-empty file path")
            import os
            from pathlib import Path
            from tkinter import messagebox

            video_path = Path(args[1]).expanduser().resolve()
            if not video_path.is_file():
                messagebox.showerror("Could not play video", f"Video file not found: {video_path}", parent=args[0].root)
                return False
            if video_path.suffix.lower() not in {".mp4", ".mkv"}:
                messagebox.showerror("Unsupported video", "Choose an .mp4 or .mkv video.", parent=args[0].root)
                return False
            start_file = getattr(os, "startfile", None)
            if start_file is None:
                messagebox.showerror(
                    "Could not play video",
                    "Opening videos through the default media player is supported on Windows.",
                    parent=args[0].root,
                )
                return False
            try:
                start_file(str(video_path))
            except OSError as error:
                messagebox.showerror("Could not play video", str(error), parent=args[0].root)
                return False
            return True

        def builtin_ui_run(interpreter, args):
            if len(args) != 1 or not isinstance(args[0], UiWindow):
                raise KraftError("uiRun(window) expects a window")
            args[0].root.mainloop()
            return None

        self.global_env.define("print", BuiltinFunction("print", builtin_print))
        self.global_env.define("scan", BuiltinFunction("scan", builtin_scan))
        self.global_env.define("ask", BuiltinFunction("ask", builtin_scan))
        self.global_env.define("len", BuiltinFunction("len", builtin_len))
        self.global_env.define("range", BuiltinFunction("range", builtin_range))
        self.global_env.define("toInt", BuiltinFunction("toInt", builtin_to_int))
        self.global_env.define("toFloat", BuiltinFunction("toFloat", builtin_to_float))
        self.global_env.define("toText", BuiltinFunction("toText", builtin_to_text))
        self.global_env.define("abs", BuiltinFunction("abs", builtin_abs))
        self.global_env.define("min", BuiltinFunction("min", builtin_min))
        self.global_env.define("max", BuiltinFunction("max", builtin_max))
        self.global_env.define("round", BuiltinFunction("round", builtin_round))
        self.global_env.define("randomInt", BuiltinFunction("randomInt", builtin_random_int))
        self.global_env.define("randomChoice", BuiltinFunction("randomChoice", builtin_random_choice))
        self.global_env.define("sum", BuiltinFunction("sum", builtin_sum))
        self.global_env.define("sorted", BuiltinFunction("sorted", builtin_sorted))
        self.global_env.define("contains", BuiltinFunction("contains", builtin_contains))
        self.global_env.define("keys", BuiltinFunction("keys", builtin_keys))
        self.global_env.define("values", BuiltinFunction("values", builtin_values))
        self.global_env.define("join", BuiltinFunction("join", builtin_join))
        self.global_env.define("split", BuiltinFunction("split", builtin_split))
        self.global_env.define("upper", BuiltinFunction(
            "upper", lambda interpreter, args: builtin_text_method(interpreter, args, "upper", "upper", 1)
        ))
        self.global_env.define("lower", BuiltinFunction(
            "lower", lambda interpreter, args: builtin_text_method(interpreter, args, "lower", "lower", 1)
        ))
        self.global_env.define("trim", BuiltinFunction(
            "trim", lambda interpreter, args: builtin_text_method(interpreter, args, "strip", "trim", 1)
        ))
        self.global_env.define("replace", BuiltinFunction(
            "replace", lambda interpreter, args: builtin_text_method(interpreter, args, "replace", "replace", 3)
        ))
        self.global_env.define("sqrt", BuiltinFunction("sqrt", builtin_sqrt))
        import math

        self.global_env.define("PI", math.pi)
        self.global_env.define("sin", BuiltinFunction(
            "sin", lambda interpreter, args: builtin_math_function(interpreter, args, "sin", math.sin)
        ))
        self.global_env.define("cos", BuiltinFunction(
            "cos", lambda interpreter, args: builtin_math_function(interpreter, args, "cos", math.cos)
        ))
        self.global_env.define("floor", BuiltinFunction(
            "floor", lambda interpreter, args: builtin_math_function(interpreter, args, "floor", math.floor)
        ))
        self.global_env.define("ceil", BuiltinFunction(
            "ceil", lambda interpreter, args: builtin_math_function(interpreter, args, "ceil", math.ceil)
        ))
        self.global_env.define("gameWindow", BuiltinFunction("gameWindow", builtin_game_window))
        self.global_env.define("gameLoop", BuiltinFunction("gameLoop", builtin_game_loop))
        self.global_env.define("gameClear", BuiltinFunction("gameClear", builtin_game_clear))
        self.global_env.define("gameRect", BuiltinFunction("gameRect", builtin_game_rect))
        self.global_env.define("gameCircle", BuiltinFunction("gameCircle", builtin_game_circle))
        self.global_env.define("gameText", BuiltinFunction("gameText", builtin_game_text))
        self.global_env.define("gameKeyDown", BuiltinFunction("gameKeyDown", builtin_game_key_down))
        self.global_env.define("gameMouseDown", BuiltinFunction("gameMouseDown", builtin_game_mouse_down))
        self.global_env.define("gameMouseX", BuiltinFunction(
            "gameMouseX", lambda interpreter, args: builtin_game_mouse_position(interpreter, args, "x")
        ))
        self.global_env.define("gameMouseY", BuiltinFunction(
            "gameMouseY", lambda interpreter, args: builtin_game_mouse_position(interpreter, args, "y")
        ))
        self.global_env.define("gameDelta", BuiltinFunction("gameDelta", builtin_game_delta))
        self.global_env.define("gameQuit", BuiltinFunction("gameQuit", builtin_game_quit))
        self.global_env.define("uiWindow", BuiltinFunction("uiWindow", builtin_ui_window))
        self.global_env.define("uiLabel", BuiltinFunction("uiLabel", builtin_ui_label))
        self.global_env.define("uiSetText", BuiltinFunction("uiSetText", builtin_ui_set_text))
        self.global_env.define("uiButton", BuiltinFunction("uiButton", builtin_ui_button))
        self.global_env.define("uiChooseVideo", BuiltinFunction("uiChooseVideo", builtin_ui_choose_video))
        self.global_env.define("playVideo", BuiltinFunction("playVideo", builtin_play_video))
        self.global_env.define("uiRun", BuiltinFunction("uiRun", builtin_ui_run))
        from types import SimpleNamespace

        self.global_env.define(
            "Console",
            SimpleNamespace(WriteLine=lambda *args: print(*args)),
        )
        self.global_env.define(
            "fmt",
            SimpleNamespace(Println=lambda *args: print(*args)),
        )

    def evaluate(self, expr, env):
        if isinstance(expr, Literal):
            return expr.value
        if isinstance(expr, Var):
            return env.get(expr.name)
        if isinstance(expr, BinaryOp):
            left = self.evaluate(expr.left, env)
            if expr.op == "and":
                return bool(left) and bool(self.evaluate(expr.right, env))
            if expr.op == "or":
                return bool(left) or bool(self.evaluate(expr.right, env))
            right = self.evaluate(expr.right, env)
            return self.apply_binary_operator(expr.op, left, right)
        if isinstance(expr, UnaryOp):
            value = self.evaluate(expr.expr, env)
            if expr.op == "-":
                return -value
            if expr.op == "not":
                return not value
            raise KraftError(f"Unsupported unary operator: {expr.op}")
        if isinstance(expr, Call):
            callee = self.evaluate(expr.callee, env)
            args = [self.evaluate(arg, env) for arg in expr.args]
            if isinstance(callee, BuiltinFunction):
                return callee.call(self, args)
            if isinstance(callee, FunctionObject):
                return callee.call(self, args)
            if callable(callee):
                return callee(*args)
            raise KraftError(f"Attempted to call non-callable: {callee!r}")
        if isinstance(expr, MemberAccess):
            obj = self.evaluate(expr.obj, env)
            if hasattr(obj, "get_member"):
                return obj.get_member(expr.member)
            return getattr(obj, expr.member)
        if isinstance(expr, NewExpr):
            class_obj = env.get(expr.class_name)
            if not isinstance(class_obj, ClassObject):
                raise KraftError(f"Unknown class: {expr.class_name}")
            args = [self.evaluate(arg, env) for arg in expr.args]
            return class_obj.instantiate(self, args)
        if isinstance(expr, ListLiteral):
            return [self.evaluate(element, env) for element in expr.elements]
        if isinstance(expr, MapLiteral):
            result = {}
            for key_expr, value_expr in expr.entries:
                key = self.evaluate(key_expr, env)
                value = self.evaluate(value_expr, env)
                try:
                    result[key] = value
                except TypeError as error:
                    raise KraftError("Map keys must be simple values such as text or numbers.") from error
            return result
        if isinstance(expr, ParallelExpr):
            return self.execute_parallel(expr, env)
        if isinstance(expr, IndexAccess):
            obj = self.evaluate(expr.obj, env)
            index = self.evaluate(expr.index, env)
            if isinstance(obj, dict):
                try:
                    return obj[index]
                except KeyError as error:
                    raise KraftError(f"This map does not have the key {index!r}.") from error
                except TypeError as error:
                    raise KraftError("Map keys must be simple values such as text or numbers.") from error
            if not isinstance(obj, (list, str, range)):
                raise KraftError("You can use [index] with a list, map, text, or range.")
            if type(index) is not int:
                raise KraftError("A list, text, or range index must be a whole number.")
            try:
                return obj[index]
            except IndexError as error:
                raise KraftError(f"Index {index} is outside the available items.") from error
        raise KraftError(f"Unsupported expression node: {type(expr).__name__}")

    def execute_parallel(self, expression, env):
        import concurrent.futures
        import os
        import sys

        if self.parallel_worker:
            raise KraftError("Parallel tasks cannot start nested parallel tasks.")
        if self.source_path is None:
            raise KraftError("Parallel tasks need to run from a saved .kraft file.")
        if not expression.tasks:
            return []

        from pathlib import Path

        source_path = str(Path(self.source_path).resolve())
        tasks = []
        for task in expression.tasks:
            function = env.get(task.callee.name)
            if not isinstance(function, FunctionObject):
                raise KraftError("Each parallel task must call a named Kraft+ function.")
            arguments = [self.evaluate(arg, env) for arg in task.args]
            _validate_parallel_value(arguments)
            tasks.append((source_path, task.callee.name, arguments, _parallel_global_snapshot(function.closure)))

        outputs = []
        results = []
        failures = []
        max_workers = min(len(tasks), os.cpu_count() or 1)
        with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(_execute_parallel_task, *task) for task in tasks]
            for index, future in enumerate(futures, start=1):
                try:
                    value, task_output = future.result()
                    _validate_parallel_value(value)
                    results.append(value)
                    outputs.append(task_output)
                except KraftError as error:
                    failures.append(f"task {index}: {error}")
                except concurrent.futures.process.BrokenProcessPool as error:
                    failures.append(f"task {index}: worker process failed ({error}).")
        if failures:
            raise KraftError("Parallel task failure(s): " + "; ".join(failures))
        for output in outputs:
            sys.stdout.write(output)
        return results

    def apply_binary_operator(self, operator, left, right):
        try:
            operations = {
                "+": lambda: left + right,
                "-": lambda: left - right,
                "*": lambda: left * right,
                "/": lambda: left / right,
                "%": lambda: left % right,
                "==": lambda: left == right,
                "!=": lambda: left != right,
                "<": lambda: left < right,
                ">": lambda: left > right,
                "<=": lambda: left <= right,
                ">=": lambda: left >= right,
                "in": lambda: left in right,
            }
            if operator not in operations:
                raise KraftError(f"Unsupported operator: {operator}")
            return operations[operator]()
        except ZeroDivisionError as error:
            raise KraftError("You cannot divide by zero.") from error
        except TypeError as error:
            if operator == "in":
                raise KraftError("The value on the right of 'in' must be a list, map, or text.") from error
            raise KraftError(f"These values cannot be used with '{operator}'.") from error

    def resolve_assignment_target(self, target, env):
        if isinstance(target, Var):
            return (lambda: env.get(target.name)), (lambda value: env.assign(target.name, value))
        if isinstance(target, MemberAccess):
            obj = self.evaluate(target.obj, env)
            if hasattr(obj, "get_member"):
                return (
                    lambda: obj.get_member(target.member),
                    lambda value: obj.set_member(target.member, value),
                )
            try:
                getattr(obj, target.member)
            except AttributeError as error:
                raise KraftError(f"This value has no member named '{target.member}'.") from error
            raise KraftError("Only Kraft+ class fields can be changed with dot notation.")
        if isinstance(target, IndexAccess):
            obj = self.evaluate(target.obj, env)
            index = self.evaluate(target.index, env)
            if isinstance(obj, dict):
                try:
                    obj[index]
                except KeyError:
                    pass
                except TypeError as error:
                    raise KraftError("Map keys must be simple values such as text or numbers.") from error
                return (
                    lambda: obj.get(index),
                    lambda value: obj.__setitem__(index, value),
                )
            if not isinstance(obj, list):
                raise KraftError("You can change an item by index only in a list or map.")
            if type(index) is not int:
                raise KraftError("A list index must be a whole number.")
            if not -len(obj) <= index < len(obj):
                raise KraftError(f"Index {index} is outside the available items.")
            return (lambda: obj[index]), (lambda value: obj.__setitem__(index, value))
        raise KraftError(f"Unsupported assignment target: {type(target).__name__}")

    def execute_block(self, block, env):
        for stmt in block.statements:
            self.execute(stmt, env)

    def execute_program(self, program):
        try:
            self.execute_block(Block(program.statements), self.global_env)
        except BreakSignal as error:
            raise KraftError("break can only be used inside a loop.") from error
        except ContinueSignal as error:
            raise KraftError("continue can only be used inside a loop.") from error
        except ReturnSignal as error:
            raise KraftError("return can only be used inside a function.") from error

    def execute(self, stmt, env):
        if isinstance(stmt, VarDecl):
            value = self.evaluate(stmt.value, env) if stmt.value is not None else None
            env.define(stmt.name, value)
            return None
        if isinstance(stmt, Assign):
            read_target, write_target = self.resolve_assignment_target(stmt.target, env)
            old_value = None
            if stmt.operator != "=":
                old_value = read_target()
            value = self.evaluate(stmt.value, env)
            if stmt.operator != "=":
                value = self.apply_binary_operator(stmt.operator, old_value, value)
            write_target(value)
            return None
        if isinstance(stmt, PrintStmt):
            print(*(self.evaluate(expr, env) for expr in stmt.expressions))
            return None
        if isinstance(stmt, ReturnStmt):
            raise ReturnSignal(self.evaluate(stmt.expr, env) if stmt.expr is not None else None)
        if isinstance(stmt, IfStmt):
            if self.evaluate(stmt.condition, env):
                self.execute_block(stmt.then_block, Environment(env))
            elif stmt.else_block is not None:
                self.execute_block(stmt.else_block, Environment(env))
            return None
        if isinstance(stmt, WhileStmt):
            while self.evaluate(stmt.condition, env):
                try:
                    self.execute_block(stmt.body, Environment(env))
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
            return None
        if isinstance(stmt, ForStmt):
            iterable = self.evaluate(stmt.iterable, env)
            try:
                iterator = iter(iterable)
            except TypeError as error:
                raise KraftError("A for loop needs a list, map, text, or range to go through.") from error
            for value in iterator:
                loop_env = Environment(env)
                loop_env.define(stmt.variable, value)
                try:
                    self.execute_block(stmt.body, loop_env)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
            return None
        if isinstance(stmt, BreakStmt):
            raise BreakSignal()
        if isinstance(stmt, ContinueStmt):
            raise ContinueSignal()
        if isinstance(stmt, FunctionDef):
            env.define(stmt.name, FunctionObject(stmt.name, stmt.params, stmt.return_type, stmt.body, env))
            return None
        if isinstance(stmt, ClassDef):
            env.define(stmt.name, ClassObject(stmt.name, stmt.members, env))
            return None
        if isinstance(stmt, Call):
            self.evaluate(stmt, env)
            return None
        if isinstance(stmt, Block):
            self.execute_block(stmt, Environment(env))
            return None
        raise KraftError(f"Unsupported statement node: {type(stmt).__name__}")


def run_file(path: str):
    with open(path, "r", encoding="utf-8-sig") as handle:
        source = handle.read()
    tokens = Lexer(source).tokenize()
    program = Parser(tokens).parse()
    interpreter = Interpreter(source_path=path)
    interpreter.execute_program(program)


def _is_parallel_safe_expression(expression, available_names):
    if isinstance(expression, Literal):
        return isinstance(expression.value, (str, int, float, bool, type(None)))
    if isinstance(expression, Var):
        return expression.name in available_names
    if isinstance(expression, (ListLiteral,)):
        return all(_is_parallel_safe_expression(value, available_names) for value in expression.elements)
    if isinstance(expression, MapLiteral):
        return all(
            _is_parallel_safe_expression(key, available_names)
            and _is_parallel_safe_expression(value, available_names)
            for key, value in expression.entries
        )
    if isinstance(expression, UnaryOp):
        return _is_parallel_safe_expression(expression.expr, available_names)
    if isinstance(expression, BinaryOp):
        return (
            _is_parallel_safe_expression(expression.left, available_names)
            and _is_parallel_safe_expression(expression.right, available_names)
        )
    return False


def _validate_parallel_value(value, seen=None):
    if seen is None:
        seen = set()
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise KraftError("Parallel task values must not contain NaN or infinity.")
        return
    if isinstance(value, list):
        if id(value) in seen:
            raise KraftError("Parallel task values cannot contain cycles.")
        seen.add(id(value))
        for item in value:
            _validate_parallel_value(item, seen)
        seen.remove(id(value))
        return
    if isinstance(value, dict):
        if id(value) in seen:
            raise KraftError("Parallel task values cannot contain cycles.")
        seen.add(id(value))
        for key, item in value.items():
            if not isinstance(key, (str, bool, int, float)) or isinstance(key, float) and not math.isfinite(key):
                raise KraftError("Parallel task map keys must be finite scalar values.")
            _validate_parallel_value(item, seen)
        seen.remove(id(value))
        return
    raise KraftError("Parallel task inputs and results must be serializable scalar, list, or map values.")


def _parallel_global_snapshot(closure):
    snapshot = {}
    while closure is not None:
        for name, value in closure.values.items():
            if name in snapshot:
                continue
            try:
                _validate_parallel_value(value)
            except KraftError:
                continue
            snapshot[name] = value
        closure = closure.parent
    return snapshot


def _execute_parallel_task(source_path, function_name, arguments, global_snapshot):
    import contextlib
    import io

    with open(source_path, "r", encoding="utf-8-sig") as handle:
        source = handle.read()
    program = Parser(Lexer(source).tokenize()).parse()
    interpreter = Interpreter(source_path=source_path, parallel_worker=True)
    available_names = set(interpreter.global_env.values)
    for statement in program.statements:
        if isinstance(statement, FunctionDef):
            interpreter.execute(statement, interpreter.global_env)
            available_names.add(statement.name)
        elif isinstance(statement, ClassDef):
            safe_defaults = all(
                member.value is None or _is_parallel_safe_expression(member.value, available_names)
                for member in statement.members if isinstance(member, FieldDecl)
            )
            if safe_defaults:
                interpreter.execute(statement, interpreter.global_env)
                available_names.add(statement.name)
        elif isinstance(statement, VarDecl) and _is_parallel_safe_expression(statement.value, available_names):
            interpreter.execute(statement, interpreter.global_env)
            available_names.add(statement.name)
    interpreter.global_env.values.update(global_snapshot)

    function = interpreter.global_env.get(function_name)
    if not isinstance(function, FunctionObject):
        raise KraftError(f"Parallel task function '{function_name}' is not available in the worker.")
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        result = function.call(interpreter, arguments)
    _validate_parallel_value(result)
    return result, output.getvalue()


def run_java_file(path: str) -> int:
    import hashlib
    import os
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    java = shutil.which("java")
    javac = shutil.which("javac")
    if java is None or javac is None:
        raise KraftError("The Java runtime needs a JDK 17 or newer. Install a JDK and add java and javac to PATH.")

    source_candidates = [
        Path(__file__).resolve().parent / "JavaRuntime" / "KraftJavaRuntime.java",
    ]
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        source_candidates.insert(
            0, Path(bundle_root) / "Kraft_Plus_Runtime" / "JavaRuntime" / "KraftJavaRuntime.java"
        )
    java_source = next((candidate for candidate in source_candidates if candidate.is_file()), None)
    if java_source is None:
        raise KraftError("The Java runtime source is missing from this Kraft+ installation.")

    source_hash = hashlib.sha256(java_source.read_bytes()).hexdigest()[:20]
    cache_base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache")) / "KraftPlus" / "java"
    cache_dir = cache_base / source_hash
    class_file = cache_dir / "KraftJavaRuntime.class"
    if not class_file.is_file():
        cache_dir.mkdir(parents=True, exist_ok=True)
        compilation = subprocess.run(
            [javac, "--release", "17", "-encoding", "UTF-8", "-d", str(cache_dir), str(java_source)],
            text=True,
            capture_output=True,
            check=False,
        )
        if compilation.returncode != 0:
            details = compilation.stderr.strip() or compilation.stdout.strip()
            raise KraftError("Could not compile the Java runtime. Check that JDK 17 or newer is installed.\n" + details)

    execution = subprocess.run(
        [java, "-cp", str(cache_dir), "KraftJavaRuntime", str(Path(path).resolve())],
        check=False,
    )
    return execution.returncode


def format_kraft_error(error: KraftError, source: str) -> str:
    import re

    match = re.search(r"(?:position|at) (\d+)", str(error))
    if match is None:
        return str(error)
    position = min(int(match.group(1)), len(source))
    line = source.count("\n", 0, position) + 1
    line_start = source.rfind("\n", 0, position) + 1
    column = position - line_start + 1
    return f"Line {line}, column {column}: {error}"


def wait_for_close():
    import os
    import sys

    if os.environ.get("KRAFT_NO_PAUSE") == "1" or not sys.stdin.isatty():
        return
    try:
        input("Press Enter to close Kraft+...")
    except EOFError:
        pass


if __name__ == "__main__":
    import multiprocessing
    import argparse
    import sys
    multiprocessing.freeze_support()
    exit_code = 0
    try:
        argument_parser = argparse.ArgumentParser(
            description="Run a Kraft+ program with the Python or Java runtime."
        )
        argument_parser.add_argument(
            "--runtime", choices=("python", "java", "auto"), default="python",
            help="Execution backend (auto currently selects Python).",
        )
        argument_parser.add_argument("script", nargs="?", help="Kraft+ source file to run.")
        arguments = argument_parser.parse_args()

        if arguments.script is not None:
            script_path = arguments.script
        else:
            from pathlib import Path

            if getattr(sys, "frozen", False):
                project_dir = Path(sys.executable).resolve().parent
            else:
                project_dir = Path(__file__).resolve().parent.parent
            script_path = str(project_dir / "examples" / "Blank.kraft")

        selected_runtime = "python" if arguments.runtime == "auto" else arguments.runtime
        if selected_runtime == "java":
            try:
                exit_code = run_java_file(script_path)
            except KraftError as error:
                print(f"Kraft+ says: {error}")
                exit_code = 1
        else:
            try:
                run_file(script_path)
            except (KraftError, OSError) as error:
                try:
                    with open(script_path, "r", encoding="utf-8-sig") as handle:
                        source = handle.read()
                except OSError:
                    source = ""
                print(f"Kraft+ says: {format_kraft_error(error, source)}")
                exit_code = 1
    finally:
        wait_for_close()

    raise SystemExit(exit_code)
