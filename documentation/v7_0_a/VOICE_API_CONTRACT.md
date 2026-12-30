# Local Voice REST API Contract (OpenAPI Snapshot)
```json
{
  "/api/v1/voice/status": {
    "get": {
      "summary": "Voice Status",
      "operationId": "voice_status_api_v1_voice_status_get",
      "responses": {
        "200": {
          "description": "Successful Response",
          "content": {
            "application/json": {
              "schema": {}
            }
          }
        }
      }
    }
  },
  "/api/v1/voice/capabilities": {
    "get": {
      "summary": "Voice Capabilities",
      "operationId": "voice_capabilities_api_v1_voice_capabilities_get",
      "responses": {
        "200": {
          "description": "Successful Response",
          "content": {
            "application/json": {
              "schema": {}
            }
          }
        }
      }
    }
  },
  "/api/v1/voice/transcribe": {
    "post": {
      "summary": "Voice Transcribe",
      "operationId": "voice_transcribe_api_v1_voice_transcribe_post",
      "parameters": [
        {
          "name": "X-Session-Token",
          "in": "header",
          "required": false,
          "schema": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "X-Session-Token"
          }
        }
      ],
      "responses": {
        "200": {
          "description": "Successful Response",
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/VoiceTranscribeResponse"
              }
            }
          }
        },
        "422": {
          "description": "Validation Error",
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/HTTPValidationError"
              }
            }
          }
        }
      }
    }
  },
  "/api/v1/voice/synthesize": {
    "post": {
      "summary": "Voice Synthesize",
      "operationId": "voice_synthesize_api_v1_voice_synthesize_post",
      "parameters": [
        {
          "name": "X-Session-Token",
          "in": "header",
          "required": false,
          "schema": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "X-Session-Token"
          }
        }
      ],
      "requestBody": {
        "required": true,
        "content": {
          "application/json": {
            "schema": {
              "$ref": "#/components/schemas/VoiceSynthesizeRequest"
            }
          }
        }
      },
      "responses": {
        "200": {
          "description": "Successful Response",
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/VoiceSynthesizeResponse"
              }
            }
          }
        },
        "422": {
          "description": "Validation Error",
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/HTTPValidationError"
              }
            }
          }
        }
      }
    }
  },
  "/api/v1/voice/cancel": {
    "post": {
      "summary": "Voice Cancel",
      "operationId": "voice_cancel_api_v1_voice_cancel_post",
      "parameters": [
        {
          "name": "X-Session-Token",
          "in": "header",
          "required": false,
          "schema": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "X-Session-Token"
          }
        }
      ],
      "requestBody": {
        "required": true,
        "content": {
          "application/json": {
            "schema": {
              "$ref": "#/components/schemas/VoiceCancelRequest"
            }
          }
        }
      },
      "responses": {
        "200": {
          "description": "Successful Response",
          "content": {
            "application/json": {
              "schema": {}
            }
          }
        },
        "422": {
          "description": "Validation Error",
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/HTTPValidationError"
              }
            }
          }
        }
      }
    }
  }
}
```
