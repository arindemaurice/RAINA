//! Constrained Tool Calling, GBNF Grammar Compiler & Strict JSON Validator (`ai/tool_selection`).
//! Author: Arinde Maurice
//!
//! Ensures `llama.cpp` emits strictly structured JSON tool intents validated by Rust.
//! The language model NEVER executes system commands directly.

use std::collections::BTreeMap;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ParamType {
    String,
    Integer,
    Boolean,
}

#[derive(Debug, Clone)]
pub struct ToolParameter {
    pub name: String,
    pub param_type: ParamType,
    pub description: String,
    pub required: bool,
}

#[derive(Debug, Clone)]
pub struct ToolSchema {
    pub name: String,
    pub description: String,
    pub parameters: Vec<ToolParameter>,
}

/// Validated structured output produced by `llama.cpp` for the Rust Agent Engine.
#[derive(Debug, Clone, PartialEq)]
pub enum ModelDecision {
    Respond {
        thought: String,
        message: String,
    },
    InvokeTool {
        thought: String,
        tool_name: String,
        arguments: BTreeMap<String, JsonValue>,
    },
}

/// Minimal RFC-8259 JSON DOM for zero-dependency structured output validation.
#[derive(Debug, Clone, PartialEq)]
pub enum JsonValue {
    Null,
    Bool(bool),
    Number(f64),
    String(String),
    Array(Vec<JsonValue>),
    Object(BTreeMap<String, JsonValue>),
}

impl JsonValue {
    pub fn as_str(&self) -> Option<&str> {
        match self {
            JsonValue::String(s) => Some(s.as_str()),
            _ => None,
        }
    }

    pub fn as_object(&self) -> Option<&BTreeMap<String, JsonValue>> {
        match self {
            JsonValue::Object(m) => Some(m),
            _ => None,
        }
    }
}

/// Builds the system-prompt specification telling the local model which structured tools exist.
pub fn render_tool_system_instructions(tools: &[ToolSchema]) -> String {
    let mut s = String::from(
        "Respond ONLY with a single valid JSON object matching:\n\
         {\"thought\":\"brief reasoning\",\"decision\":{\"type\":\"respond\",\"message\":\"spoken reply\"}}\n\
         OR to invoke an authorised local tool:\n\
         {\"thought\":\"brief reasoning\",\"decision\":{\"type\":\"tool_call\",\"tool\":\"<name>\",\"arguments\":{...}}}\n\n\
         Available Local Tools:\n",
    );
    for t in tools {
        s.push_str(&format!("- {} : {}\n", t.name, t.description));
        for p in &t.parameters {
            let ty = match p.param_type {
                ParamType::String => "string",
                ParamType::Integer => "integer",
                ParamType::Boolean => "boolean",
            };
            s.push_str(&format!(
                "    arg `{}` ({}, required={}): {}\n",
                p.name, ty, p.required, p.description
            ));
        }
    }
    s
}

/// Compiles registered `ToolSchema` definitions into a formal `llama.cpp` GBNF grammar
/// so token sampling cannot produce invalid syntax or hallucinated tool names.
pub fn compile_tool_call_gbnf(tools: &[ToolSchema]) -> String {
    let mut g = String::new();
    g.push_str("root ::= \"{\" ws \"\\\"thought\\\":\" ws string \",\" ws \"\\\"decision\\\":\" ws decision ws \"}\" ws\n");

    let mut alts = vec!["respond-obj".to_string()];
    for (idx, _) in tools.iter().enumerate() {
        alts.push(format!("tool-call-{}", idx));
    }
    g.push_str(&format!("decision ::= {}\n", alts.join(" | ")));
    g.push_str("respond-obj ::= \"{\" ws \"\\\"type\\\":\" ws \"\\\"respond\\\"\" \",\" ws \"\\\"message\\\":\" ws string ws \"}\"\n");

    for (idx, tool) in tools.iter().enumerate() {
        let mut arg_fields = Vec::new();
        for (p_idx, param) in tool.parameters.iter().enumerate() {
            let val_rule = match param.param_type {
                ParamType::String => "string",
                ParamType::Integer => "integer",
                ParamType::Boolean => "boolean",
            };
            let rule_name = format!("t{}-arg{}", idx, p_idx);
            g.push_str(&format!(
                "{} ::= \"\\\"{}\\\":\" ws {}\n",
                rule_name, param.name, val_rule
            ));
            arg_fields.push(rule_name);
        }

        let args_body = if arg_fields.is_empty() {
            "\"{\" ws \"}\"".to_string()
        } else {
            format!("\"{{\" ws {} ws \"}}\"", arg_fields.join(" \",\" ws "))
        };

        g.push_str(&format!(
            "tool-call-{} ::= \"{{\" ws \"\\\"type\\\":\" ws \"\\\"tool_call\\\"\" \",\" ws \"\\\"tool\\\":\" ws \"\\\"{}\\\"\" \",\" ws \"\\\"arguments\\\":\" ws {} ws \"}}\"\n",
            idx, tool.name, args_body
        ));
    }

    g.push_str(
        concat!(
            "string ::= \"\\\"\" ([^\"\\\\\\x7F\\x00-\\x1F] | \"\\\\\" ([\"\\\\/bfnrt] | \"u\" [0-9a-fA-F]{4}))* \"\\\"\"\n",
            "integer ::= \"-\"? (\"0\" | [1-9] [0-9]*)\n",
            "boolean ::= \"true\" | \"false\"\n",
            "ws ::= [ \\t\\n\\r]*\n"
        ),
    );
    g
}

/// Parses raw model output JSON and validates tool name + required parameter types against `tools`.
pub fn parse_and_validate_decision(
    raw_output: &str,
    tools: &[ToolSchema],
) -> Result<ModelDecision, String> {
    // Extract outermost JSON object if surrounded by whitespace
    let trimmed = extract_json_slice(raw_output)?;
    let root = parse_json(trimmed)?;
    let obj = root
        .as_object()
        .ok_or_else(|| "Root decision must be a JSON object".to_string())?;

    let thought = obj
        .get("thought")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_string();

    let dec = obj
        .get("decision")
        .and_then(|v| v.as_object())
        .ok_or_else(|| "Missing 'decision' object in model output".to_string())?;

    let kind = dec
        .get("type")
        .and_then(|v| v.as_str())
        .ok_or_else(|| "Missing 'decision.type' string".to_string())?;

    match kind {
        "respond" => {
            let msg = dec
                .get("message")
                .and_then(|v| v.as_str())
                .ok_or_else(|| "Missing 'decision.message' string".to_string())?;
            Ok(ModelDecision::Respond {
                thought,
                message: msg.to_string(),
            })
        }
        "tool_call" => {
            let tool_name = dec
                .get("tool")
                .and_then(|v| v.as_str())
                .ok_or_else(|| "Missing 'decision.tool' string".to_string())?;

            let schema = tools
                .iter()
                .find(|t| t.name == tool_name)
                .ok_or_else(|| format!("Model requested unregistered tool '{}'", tool_name))?;

            let args_map = dec
                .get("arguments")
                .and_then(|v| v.as_object())
                .cloned()
                .ok_or_else(|| "Missing 'decision.arguments' object".to_string())?;

            for param in &schema.parameters {
                if let Some(val) = args_map.get(&param.name) {
                    let type_ok = match (&param.param_type, val) {
                        (ParamType::String, JsonValue::String(_)) => true,
                        (ParamType::Integer, JsonValue::Number(n)) => n.fract() == 0.0,
                        (ParamType::Boolean, JsonValue::Bool(_)) => true,
                        _ => false,
                    };
                    if !type_ok {
                        return Err(format!(
                            "Tool '{}' parameter '{}' failed type validation",
                            tool_name, param.name
                        ));
                    }
                } else if param.required {
                    return Err(format!(
                        "Tool '{}' is missing required parameter '{}'",
                        tool_name, param.name
                    ));
                }
            }

            Ok(ModelDecision::InvokeTool {
                thought,
                tool_name: tool_name.to_string(),
                arguments: args_map,
            })
        }
        other => Err(format!("Unsupported decision.type '{}'", other)),
    }
}

fn extract_json_slice(s: &str) -> Result<&str, String> {
    let start = s
        .find('{')
        .ok_or_else(|| "No JSON '{' found in model output".to_string())?;
    let end = s
        .rfind('}')
        .ok_or_else(|| "No closing '}' found in model output".to_string())?;
    if end < start {
        return Err("Malformed JSON braces in model output".to_string());
    }
    Ok(&s[start..=end])
}

pub fn parse_json(input: &str) -> Result<JsonValue, String> {
    let mut p = JsonParser {
        bytes: input.as_bytes(),
        pos: 0,
    };
    let val = p.parse_value()?;
    p.skip_ws();
    if p.pos != p.bytes.len() {
        return Err(format!("Unexpected trailing characters at byte {}", p.pos));
    }
    Ok(val)
}

struct JsonParser<'a> {
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> JsonParser<'a> {
    fn skip_ws(&mut self) {
        while self.pos < self.bytes.len() && self.bytes[self.pos].is_ascii_whitespace() {
            self.pos += 1;
        }
    }

    fn peek(&self) -> Option<u8> {
        self.bytes.get(self.pos).copied()
    }

    fn parse_value(&mut self) -> Result<JsonValue, String> {
        self.skip_ws();
        match self.peek() {
            Some(b'{') => self.parse_object(),
            Some(b'[') => self.parse_array(),
            Some(b'"') => self.parse_string().map(JsonValue::String),
            Some(b't') | Some(b'f') => self.parse_bool(),
            Some(b'n') => self.parse_null(),
            Some(c) if c == b'-' || c.is_ascii_digit() => self.parse_number(),
            Some(c) => Err(format!("Unexpected character '{}' at pos {}", c as char, self.pos)),
            None => Err("Unexpected end of JSON input".to_string()),
        }
    }

    fn parse_object(&mut self) -> Result<JsonValue, String> {
        self.pos += 1; // '{'
        self.skip_ws();
        let mut map = BTreeMap::new();
        if self.peek() == Some(b'}') {
            self.pos += 1;
            return Ok(JsonValue::Object(map));
        }
        loop {
            self.skip_ws();
            if self.peek() != Some(b'"') {
                return Err(format!("Expected object key string at pos {}", self.pos));
            }
            let key = self.parse_string()?;
            self.skip_ws();
            if self.peek() != Some(b':') {
                return Err(format!("Expected ':' after key '{}' at pos {}", key, self.pos));
            }
            self.pos += 1;
            let val = self.parse_value()?;
            map.insert(key, val);
            self.skip_ws();
            match self.peek() {
                Some(b',') => {
                    self.pos += 1;
                }
                Some(b'}') => {
                    self.pos += 1;
                    break;
                }
                _ => return Err(format!("Expected ',' or '}}' at pos {}", self.pos)),
            }
        }
        Ok(JsonValue::Object(map))
    }

    fn parse_array(&mut self) -> Result<JsonValue, String> {
        self.pos += 1; // '['
        self.skip_ws();
        let mut items = Vec::new();
        if self.peek() == Some(b']') {
            self.pos += 1;
            return Ok(JsonValue::Array(items));
        }
        loop {
            items.push(self.parse_value()?);
            self.skip_ws();
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b']') => {
                    self.pos += 1;
                    break;
                }
                _ => return Err(format!("Expected ',' or ']' at pos {}", self.pos)),
            }
        }
        Ok(JsonValue::Array(items))
    }

    fn parse_string(&mut self) -> Result<String, String> {
        self.pos += 1; // '"'
        let mut out = String::new();
        while self.pos < self.bytes.len() {
            let b = self.bytes[self.pos];
            self.pos += 1;
            if b == b'"' {
                return Ok(out);
            }
            if b == b'\\' {
                if self.pos >= self.bytes.len() {
                    return Err("Unterminated escape in JSON string".to_string());
                }
                let esc = self.bytes[self.pos];
                self.pos += 1;
                match esc {
                    b'"' => out.push('"'),
                    b'\\' => out.push('\\'),
                    b'/' => out.push('/'),
                    b'b' => out.push('\u{0008}'),
                    b'f' => out.push('\u{000c}'),
                    b'n' => out.push('\n'),
                    b'r' => out.push('\r'),
                    b't' => out.push('\t'),
                    b'u' => {
                        if self.pos + 4 > self.bytes.len() {
                            return Err("Short \\u escape".to_string());
                        }
                        let hex = std::str::from_utf8(&self.bytes[self.pos..self.pos + 4])
                            .map_err(|_| "Invalid hex in \\u escape")?;
                        let code = u32::from_str_radix(hex, 16)
                            .map_err(|_| "Invalid hex digits in \\u escape")?;
                        self.pos += 4;
                        if let Some(ch) = char::from_u32(code) {
                            out.push(ch);
                        }
                    }
                    other => out.push(other as char),
                }
            } else {
                // Reconstruct multi-byte UTF-8 sequences cleanly
                self.pos -= 1;
                let rest = std::str::from_utf8(&self.bytes[self.pos..])
                    .map_err(|_| "Invalid UTF-8 in JSON string")?;
                let ch = rest.chars().next().unwrap();
                out.push(ch);
                self.pos += ch.len_utf8();
            }
        }
        Err("Unterminated JSON string".to_string())
    }

    fn parse_bool(&mut self) -> Result<JsonValue, String> {
        if self.bytes[self.pos..].starts_with(b"true") {
            self.pos += 4;
            Ok(JsonValue::Bool(true))
        } else if self.bytes[self.pos..].starts_with(b"false") {
            self.pos += 5;
            Ok(JsonValue::Bool(false))
        } else {
            Err(format!("Invalid boolean at pos {}", self.pos))
        }
    }

    fn parse_null(&mut self) -> Result<JsonValue, String> {
        if self.bytes[self.pos..].starts_with(b"null") {
            self.pos += 4;
            Ok(JsonValue::Null)
        } else {
            Err(format!("Invalid null at pos {}", self.pos))
        }
    }

    fn parse_number(&mut self) -> Result<JsonValue, String> {
        let start = self.pos;
        if self.peek() == Some(b'-') {
            self.pos += 1;
        }
        while let Some(c) = self.peek() {
            if c.is_ascii_digit() || matches!(c, b'.' | b'e' | b'E' | b'+' | b'-') {
                self.pos += 1;
            } else {
                break;
            }
        }
        let slice = std::str::from_utf8(&self.bytes[start..self.pos])
            .map_err(|_| "Invalid number encoding")?;
        let num: f64 = slice
            .parse()
            .map_err(|_| format!("Invalid JSON number '{}'", slice))?;
        Ok(JsonValue::Number(num))
    }
}

/// Built-in core diagnostic & filesystem tools exposed to Stage 2/3 structured tool calling.
pub fn default_stage2_tools() -> Vec<ToolSchema> {
    vec![
        ToolSchema {
            name: "inspect_system_hardware".to_string(),
            description: "Queries live CPU, RAM, GPU/VRAM, and disk space from the local OS.".to_string(),
            parameters: vec![ToolParameter {
                name: "detail_level".to_string(),
                param_type: ParamType::String,
                description: "summary or full".to_string(),
                required: true,
            }],
        },
        ToolSchema {
            name: "list_directory".to_string(),
            description: "Lists files and folders inside an authorised local directory.".to_string(),
            parameters: vec![ToolParameter {
                name: "path".to_string(),
                param_type: ParamType::String,
                description: "Absolute or workspace-relative directory path".to_string(),
                required: true,
            }],
        },
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_gbnf_generation_and_tool_call_validation() {
        let tools = default_stage2_tools();
        let gbnf = compile_tool_call_gbnf(&tools);
        assert!(gbnf.contains("inspect_system_hardware"));
        assert!(gbnf.contains("list_directory"));

        let valid_json = r#"{"thought":"User asked to check RAM and CPU.","decision":{"type":"tool_call","tool":"inspect_system_hardware","arguments":{"detail_level":"full"}}}"#;
        let dec = parse_and_validate_decision(valid_json, &tools).expect("valid tool call");
        match dec {
            ModelDecision::InvokeTool { tool_name, arguments, .. } => {
                assert_eq!(tool_name, "inspect_system_hardware");
                assert_eq!(arguments.get("detail_level").and_then(|v| v.as_str()), Some("full"));
            }
            _ => panic!("expected InvokeTool"),
        }

        // Reject unregistered hallucinated tool
        let bad_tool = r#"{"thought":"hack","decision":{"type":"tool_call","tool":"format_drive","arguments":{}}}"#;
        assert!(parse_and_validate_decision(bad_tool, &tools).is_err());
    }
}
