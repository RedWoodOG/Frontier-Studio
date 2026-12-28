//! Language adapters return observed syntax facts. Ownership is a separate decision.
use serde_json::{json, Value};
use std::io::{self, Read};
use tree_sitter::{Node, Parser};

fn walk(node: Node, code: &str, scope: &str, rows: &mut Vec<Value>) {
    let field = |n: &str| node.child_by_field_name(n);
    let text = |x: Node| {
        x.utf8_text(code.as_bytes())
            .unwrap_or("")
            .chars()
            .take(180)
            .collect::<String>()
    };
    let mut name = String::new();
    let kind = match node.kind() {
        "class_specifier" | "struct_specifier" | "class_declaration" => {
            name = field("name").map(text).unwrap_or_default();
            "type"
        }
        "function_definition" | "function_declaration" | "method_definition" | "arrow_function" => {
            let mut decl = field("declarator").or_else(|| field("name"));
            if node.kind() == "arrow_function" {
                decl = node.parent().and_then(|x| x.child_by_field_name("name"))
            }
            while let Some(next) = decl.and_then(|d| d.child_by_field_name("declarator")) {
                decl = Some(next)
            }
            name = decl.map(text).unwrap_or_default();
            "function"
        }
        "call_expression" => {
            name = field("function").map(text).unwrap_or_default();
            "call"
        }
        "preproc_include" | "import_statement" => {
            name = field("path")
                .or_else(|| field("source"))
                .map(text)
                .unwrap_or_default();
            "dependency"
        }
        _ => "",
    };
    if !name.is_empty() {
        rows.push(
            json!({"kind":kind,"name":name,"inside":scope,"line":node.start_position().row+1}),
        );
    }
    let owner = if (kind == "function" || kind == "type") && !name.is_empty() {
        name.as_str()
    } else {
        scope
    };
    let mut cursor = node.walk();
    for c in node.named_children(&mut cursor) {
        walk(c, code, owner, rows)
    }
}
fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let docs: Value = serde_json::from_str(&input).unwrap();
    let mut result = Vec::new();
    let mut parser = Parser::new();
    for d in docs.as_array().unwrap() {
        let language = match d["language"].as_str().unwrap() {
            "cpp" => tree_sitter_cpp::LANGUAGE.into(),
            "javascript" => tree_sitter_javascript::LANGUAGE.into(),
            _ => continue,
        };
        parser.set_language(&language).unwrap();
        let code = d["text"].as_str().unwrap();
        let tree = parser.parse(code, None).unwrap();
        let mut facts = Vec::new();
        walk(tree.root_node(), code, "", &mut facts);
        result.push(json!({"path":d["path"],"partial":tree.root_node().has_error(),"facts":facts}));
    }
    println!(
        "{}",
        json!({"schema":"studio.syntax.v1","documents":result})
    );
}
