// Power Query (M): Gaming_LTV_Cohort_Analytics
//
// 1. Главная > Преобразование данных > Управление параметрами > Создать параметр.
//    Имя: ProjectFolder, тип: Текст, значение: полный путь к папке проекта без обратной черты в конце.
// 2. Для каждого блока ниже: Создать источник > Пустой запрос > Расширенный редактор,
//    вставьте блок целиком и назовите запрос так, как написано после "---".

// --- users: игроки
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\processed\user_features.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"user_id", Int64.Type},
        {"install_date", type date},
        {"install_month", type text},
        {"channel", type text},
        {"country", type text},
        {"os", type text},
        {"device_tier", type text},
        {"is_tracked", type logical},
        {"days_observed", Int64.Type},
        {"iap_revenue", type number},
        {"purchases", Int64.Type},
        {"ad_revenue", type number},
        {"active_days", type number},
        {"max_day_active", type number}
    }, "en-US")
in
    Typed

// --- sessions: сессии
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\sessions.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"user_id", Int64.Type},
        {"date", type date},
        {"session_min", type number},
        {"is_first_day", Int64.Type}
    }, "en-US")
in
    Typed

// --- purchases: покупки
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\iap_purchases.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"user_id", Int64.Type},
        {"ts", type datetime},
        {"amount_usd", type number},
        {"iap_item", type text}
    }, "en-US")
in
    Typed

// --- channels: цена установки
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\cac.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"channel", type text},
        {"cac", type number}
    }, "en-US")
in
    Typed

// --- retention_curve: удержание по дням
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\processed\retention_curve.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"day", Int64.Type},
        {"retention", type number}
    }, "en-US")
in
    Typed

// --- dim_date: календарь
let
    StartDate = #date(2024, 1, 1),
    EndDate = #date(2025, 12, 31),
    Days = List.Dates(StartDate, Duration.Days(EndDate - StartDate) + 1, #duration(1, 0, 0, 0)),
    Source = Table.FromList(Days, Splitter.SplitByNothing(), {"date"}),
    Typed = Table.TransformColumnTypes(Source, {{"date", type date}}),
    Year = Table.AddColumn(Typed, "year", each Date.Year([date]), Int64.Type),
    Quarter = Table.AddColumn(Year, "quarter", each Date.QuarterOfYear([date]), Int64.Type),
    MonthNumber = Table.AddColumn(Quarter, "month_number", each Date.Month([date]), Int64.Type),
    MonthStart = Table.AddColumn(MonthNumber, "month_start", each Date.StartOfMonth([date]), type date),
    Weekend = Table.AddColumn(MonthStart, "is_weekend", each Date.DayOfWeek([date], Day.Monday) >= 5, type logical)
in
    Weekend
