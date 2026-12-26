FROM mcr.microsoft.com/dotnet/sdk:10.0.302-noble
RUN apt-get update && apt-get install -y --no-install-recommends python3 && rm -rf /var/lib/apt/lists/*
WORKDIR /lab
COPY . .
RUN dotnet restore --locked-mode && dotnet build -c Release --no-restore -warnaserror
USER $APP_UID
CMD ["python3", "-X", "utf8", "-B", "replay.py"]
