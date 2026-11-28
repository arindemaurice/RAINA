//! Real Network Adapter, Hostname, DNS & Interface Discovery (`hardware/network`).
//! Author: Arinde Maurice
//!
//! Inspects local network interfaces and configuration without sending external telemetry packets.

use std::net::UdpSocket;
use std::process::Command;

use crate::escape_json;

#[derive(Debug, Clone)]
pub struct NetworkSummary {
    pub hostname: String,
    pub primary_lan_ipv4: String,
    pub adapters: Vec<String>,
    pub dns_servers: Vec<String>,
}

impl NetworkSummary {
    pub fn to_json(&self) -> String {
        let ad: Vec<String> = self.adapters.iter().map(|a| format!("\"{}\"", escape_json(a))).collect();
        let dns: Vec<String> = self.dns_servers.iter().map(|d| format!("\"{}\"", escape_json(d))).collect();
        format!(
            "{{\"hostname\":\"{}\",\"primary_lan_ipv4\":\"{}\",\"adapters\":[{}],\"dns_servers\":[{}]}}",
            escape_json(&self.hostname),
            escape_json(&self.primary_lan_ipv4),
            ad.join(","),
            dns.join(",")
        )
    }
}

pub fn probe_network() -> NetworkSummary {
    let hostname = std::env::var("COMPUTERNAME")
        .or_else(|_| std::env::var("HOSTNAME"))
        .unwrap_or_else(|_| "localhost".to_string());

    // Local routing table lookup via non-transmitting UDP bind trick (sends 0 packets on wire)
    let primary_lan_ipv4 = UdpSocket::bind("0.0.0.0:0")
        .and_then(|s| {
            let _ = s.connect("192.168.1.1:80");
            s.local_addr()
        })
        .map(|a| a.ip().to_string())
        .unwrap_or_else(|_| "127.0.0.1".to_string());

    let mut adapters = Vec::new();
    let mut dns_servers = Vec::new();

    #[cfg(target_os = "windows")]
    {
        if let Ok(out) = Command::new("ipconfig").arg("/all").output() {
            let text = String::from_utf8_lossy(&out.stdout);
            for line in text.lines() {
                let trimmed = line.trim();
                if line.ends_with(':') && !line.starts_with(' ') && trimmed != "Windows IP Configuration" {
                    adapters.push(trimmed.trim_end_matches(':').to_string());
                } else if trimmed.starts_with("DNS Servers") {
                    if let Some((_, val)) = trimmed.split_once(':') {
                        let v = val.trim();
                        if !v.is_empty() {
                            dns_servers.push(v.to_string());
                        }
                    }
                }
            }
        }
    }

    NetworkSummary {
        hostname,
        primary_lan_ipv4,
        adapters,
        dns_servers,
    }
}
