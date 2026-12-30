// Compile against the exact target release. NETLOAD only after human approval.
// CADSKILLINSPECT is read-only. CADSKILLBOX writes a new drawing only.
using System;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using App=Autodesk.AutoCAD.ApplicationServices.Core.Application;
using System.IO;
using System.Collections.Generic;

public sealed class CadSkillCommands {
    [CommandMethod("CADSKILLINSPECT",CommandFlags.Modal)]
    public static void Inspect(){
        var doc=App.DocumentManager.MdiActiveDocument;
        var db=doc.Database;
        var counts=new SortedDictionary<string,int>();
        using(var tr=db.TransactionManager.StartOpenCloseTransaction()){
            var bt=(BlockTable)tr.GetObject(db.BlockTableId,OpenMode.ForRead);
            var ms=(BlockTableRecord)tr.GetObject(bt[BlockTableRecord.ModelSpace],OpenMode.ForRead);
            foreach(ObjectId id in ms){
                var e=(Entity)tr.GetObject(id,OpenMode.ForRead);
                string key=id.ObjectClass.DxfName;
                counts[key]=counts.ContainsKey(key)?counts[key]+1:1;
                var dim=e as Dimension;
                if(dim!=null)doc.Editor.WriteMessage("\nDIM {0} value={1} text={2}",e.Handle,dim.Measurement,dim.DimensionText);
                var br=e as BlockReference;
                if(br!=null && br.IsDynamicBlock)
                    foreach(DynamicBlockReferenceProperty p in br.DynamicBlockReferencePropertyCollection)
                        doc.Editor.WriteMessage("\nBLOCK {0}: {1}={2}",e.Handle,p.PropertyName,p.Value);
            }
            foreach(var kv in counts)doc.Editor.WriteMessage("\n{0} {1}",kv.Key,kv.Value);
            tr.Commit();
        }
    }

    [CommandMethod("CADSKILLBOX",CommandFlags.Modal)]
    public static void MakeBox(){
        var output=Environment.GetEnvironmentVariable("CAD_OUT");
        if(String.IsNullOrEmpty(output) || !Directory.Exists(output))throw new InvalidOperationException("Use reviewed output folder");
        string path=Path.Combine(output,"box.dwg");
        if(File.Exists(path))throw new IOException("Destination exists");
        using(var db=new Database(true,true)){
            db.Insunits=UnitsValue.Millimeters;
            using(var tx=db.TransactionManager.StartTransaction()){
                var bt=(BlockTable)tx.GetObject(db.BlockTableId,OpenMode.ForRead);
                var ms=(BlockTableRecord)tx.GetObject(bt[BlockTableRecord.ModelSpace],OpenMode.ForWrite);
                var b=new Solid3d();
                b.SetDatabaseDefaults(db);
                b.CreateBox(120,70,20);
                ms.AppendEntity(b);
                tx.AddNewlyCreatedDBObject(b,true);
                tx.Commit();
            }
            db.SaveAs(path,DwgVersion.Current);
        }
        using(var check=new Database(false,true)){
            check.ReadDwgFile(path,FileOpenMode.OpenForReadAndAllShare,false,"");
            using(var tx=check.TransactionManager.StartOpenCloseTransaction()){
                var bt=(BlockTable)tx.GetObject(check.BlockTableId,OpenMode.ForRead);
                var ms=(BlockTableRecord)tx.GetObject(bt[BlockTableRecord.ModelSpace],OpenMode.ForRead);
                int count=0;
                foreach(ObjectId id in ms){
                    var body=tx.GetObject(id,OpenMode.ForRead) as Solid3d;
                    if(body==null || Math.Abs(body.MassProperties.Volume-168000)>0.001)
                        throw new InvalidDataException("Volume check failed");
                    ++count;
                }
                if(count!=1)throw new InvalidDataException("Wrong solid count");
                tx.Commit();
            }
        }
        App.DocumentManager.MdiActiveDocument.Editor.WriteMessage("\nREOPENED box.dwg 1 solid 168000 mm3");
    }
}
