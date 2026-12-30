{{- define "firefly-arc.fullname" -}}
{{- if contains .Chart.Name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name .Chart.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{/* Aufruf: include "firefly-arc.selectorLabels" (list . "frontend") */}}
{{- define "firefly-arc.selectorLabels" -}}
{{- $ := index . 0 -}}
app.kubernetes.io/name: {{ $.Chart.Name }}
app.kubernetes.io/instance: {{ $.Release.Name }}
app.kubernetes.io/component: {{ index . 1 }}
{{- end -}}

{{- define "firefly-arc.labels" -}}
{{- $ := index . 0 -}}
{{ include "firefly-arc.selectorLabels" . }}
app.kubernetes.io/version: {{ $.Chart.AppVersion | quote }}
app.kubernetes.io/part-of: {{ $.Chart.Name }}
app.kubernetes.io/managed-by: {{ $.Release.Service }}
helm.sh/chart: {{ printf "%s-%s" $.Chart.Name $.Chart.Version }}
{{- end -}}

{{/* Image mit optionaler eigener Registry davor.
Aufruf: include "firefly-arc.imageRef" (list . "ollama/ollama" "0.6.8") */}}
{{- define "firefly-arc.imageRef" -}}
{{- $ := index . 0 -}}
{{- $ref := printf "%s:%s" (index . 1) (toString (index . 2)) -}}
{{- with $.Values.global.imageRegistry -}}
{{- printf "%s/%s" (trimSuffix "/" .) $ref -}}
{{- else -}}
{{- $ref -}}
{{- end -}}
{{- end -}}

{{/* Eigene Images. Aufruf: include "firefly-arc.image" (list . .Values.frontend.tag) */}}
{{- define "firefly-arc.image" -}}
{{- $ := index . 0 -}}
{{- include "firefly-arc.imageRef" (list $ $.Values.image.repository (index . 1)) -}}
{{- end -}}

{{- define "firefly-arc.imagePullSecrets" -}}
{{- with .Values.imagePullSecrets }}
imagePullSecrets:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- end -}}

{{/* LLM: llm.baseUrl (Kurzform, z. B. als Argo-CD-Parameter) schaltet auf einen
OpenAI-kompatiblen Server um und hat Vorrang vor llm.openai.baseUrl */}}
{{- define "firefly-arc.llmProvider" -}}
{{- if .Values.llm.baseUrl -}}openai{{- else -}}{{ .Values.llm.provider }}{{- end -}}
{{- end -}}

{{- define "firefly-arc.llmBaseUrl" -}}
{{- .Values.llm.baseUrl | default .Values.llm.openai.baseUrl -}}
{{- end -}}

{{- define "firefly-arc.llmModel" -}}
{{- .Values.llm.model | default .Values.llm.openai.model -}}
{{- end -}}

{{- define "firefly-arc.ollamaUrl" -}}
{{- if .Values.llm.ollama.url -}}
{{- .Values.llm.ollama.url -}}
{{- else -}}
{{- printf "http://%s-ollama:11434" (include "firefly-arc.fullname" .) -}}
{{- end -}}
{{- end -}}

{{/* nginx-Konfiguration der Oberfläche (wie frontend/nginx.conf, nur mit dem Service-Namen im Cluster) */}}
{{- define "firefly-arc.nginxConf" -}}
server {
    listen 8080;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;
    client_max_body_size {{ add .Values.profileService.maxUploadMb 1 }}m;

    location /api/ {
        proxy_pass http://{{ include "firefly-arc.fullname" . }}-profile-service:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        # Der Lebenslauf-Import mit einem lokalen Modell kann einige Minuten dauern
        proxy_read_timeout 1300s;
        proxy_send_timeout 1300s;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }

    location ~* \.(js|css)$ {
        add_header Cache-Control "no-cache";
    }
}
{{- end -}}

{{/* Gemeinsame Pod-Einstellungen */}}
{{- define "firefly-arc.scheduling" -}}
{{- with .Values.nodeSelector }}
nodeSelector:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- with .Values.tolerations }}
tolerations:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- with .Values.affinity }}
affinity:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- end -}}

{{- define "firefly-arc.containerSecurity" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities: { drop: ["ALL"] }
{{- end -}}
