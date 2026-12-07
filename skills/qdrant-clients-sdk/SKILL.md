---
name: qdrant-clients-sdk
description: "Qdrant provides client SDKs for various programming languages, allowing easy integration with Qdrant deployments, including a separate Serverless client in each library (QdrantServerless in Python)."
allowed-tools:
  - Read
  - Grep
  - Glob
  - Bash
---

# Qdrant Clients SDK

Qdrant has the following officially supported client SDKs:

- Python — [qdrant-client](https://github.com/qdrant/qdrant-client) · Installation: `pip install qdrant-client[fastembed]`
- JavaScript / TypeScript — [qdrant-js](https://github.com/qdrant/qdrant-js) · Installation: `npm install @qdrant/js-client-rest`
- Rust — [rust-client](https://github.com/qdrant/rust-client) · Installation: `cargo add qdrant-client`
- Go — [go-client](https://github.com/qdrant/go-client) · Installation: `go get github.com/qdrant/go-client`
- .NET — [qdrant-dotnet](https://github.com/qdrant/qdrant-dotnet) · Installation: `dotnet add package Qdrant.Client`
- Java — [java-client](https://github.com/qdrant/java-client) · Available on Maven Central: https://central.sonatype.com/artifact/io.qdrant/client



## Serverless Client

A Serverless space needs the library's separate Serverless client, not the cluster client [Serverless client libraries](https://skills.qdrant.tech/md/documentation/interfaces/?s=serverless-client-libraries)

- Python: `QdrantServerless`, or `AsyncQdrantServerless`. Rust: `QdrantServerless`. Go: `serverless.NewClient`. .NET and Java: `QdrantServerlessClient`. The docs list no JavaScript or TypeScript Serverless client
- During the beta the install steps may differ from the cluster package, so follow [Connect to a space](https://skills.qdrant.tech/md/documentation/serverless/connect/) for the install command
- Queries work as on a cluster, but collection management, writes by filter, and aliases don't; see the [Serverless skill](../qdrant-serverless/SKILL.md) [API differences](https://skills.qdrant.tech/md/documentation/interfaces/?s=api-differences)
- Always pass `wait` explicitly: the Python Serverless client defaults to `false`, while the Python cluster client defaults to `true` [Updates](https://skills.qdrant.tech/md/documentation/interfaces/?s=updates)


## API Reference

All interaction with Qdrant can happen through the REST API or gRPC API. We recommend using the REST API if you are using Qdrant for the first time or working on a prototype.

* REST API - [OpenAPI Reference](https://skills.qdrant.tech/api-reference.md) - [GitHub](https://github.com/qdrant/qdrant/blob/master/docs/redoc/master/openapi.json)
* gRPC API - [gRPC protobuf definitions](https://github.com/qdrant/qdrant/tree/master/lib/api/src/grpc/proto)

## Code examples

To obtain code examples for a specific client and use case, you can send a search request to the library of curated code snippets for the Qdrant client.

```bash
curl -X GET "https://skills.qdrant.tech/snippets/search?language=python&query=how+to+upload+points"
```

Available languages: `python`, `typescript`, `rust`, `java`, `go`, `csharp`


Each result is a markdown section with the client, the source page, a short description, and the code:

```markdown
## Snippet 1

*qdrant-client* (vlatest) — <source page URL>

<what the snippet does and which options it uses>

<code block>
```

Default response format is markdown, if snippet output is required in JSON format, you can add `&format=json` to the query string.
